"""Idempotent source-traced geography and JHU provincial archive import."""
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert
from .db import SessionLocal
from . import models as m
from .dependencies import safe_file


def seed_dir():
    return Path(os.getenv('GEOGRAPHY_LABELS_PATH', str(Path(__file__).resolve().parents[2] / 'data/country-labels.json'))).parent


def geometry(db, value):
    if value.get('type') not in ('Polygon', 'MultiPolygon'):
        raise ValueError('Expected source polygon')
    g = func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(value)), 4326)
    valid = bool(db.scalar(select(func.ST_IsValid(g))))
    if not valid:
        g = func.ST_CollectionExtract(func.ST_MakeValid(g), 3)
    g = func.ST_Multi(g)
    west, south, east, north, empty = db.execute(select(func.ST_XMin(g), func.ST_YMin(g), func.ST_XMax(g), func.ST_YMax(g), func.ST_IsEmpty(g))).one()
    if empty or not (-180.000001 <= west <= east <= 180.000001 and -90 <= south <= north <= 90):
        raise ValueError('Source geography outside WGS84 bounds')
    return g, not valid


def ingest():
    directory = seed_dir()
    world = directory / 'countries.geojson'; provincial = directory / 'china-provinces.geojson'
    archive = directory / 'JHU-confirmed-global.csv'
    citation = json.loads((directory / 'JHU-SOURCE.json').read_text(encoding='utf-8'))
    raw = archive.read_bytes(); digest = hashlib.sha256(raw).hexdigest()
    if digest != citation['sha256']:
        raise ValueError('JHU archive differs from verified source hash; review a new version before import')
    world_hash = hashlib.sha256(world.read_bytes()).hexdigest(); province_hash = hashlib.sha256(provincial.read_bytes()).hexdigest()
    with archive.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file)
        dates = [(key, datetime.strptime(key, '%m/%d/%y').date()) for key in reader.fieldnames[4:]]
        source_rows = [r for r in reader if r['Country/Region'] == 'China' and r['Province/State'] != 'Unknown']
    by_name = {r['Province/State']: r for r in source_rows}
    with SessionLocal() as db:
        countries = {c.iso2: c for c in db.scalars(select(m.Country))}
        world_features = json.loads(world.read_text(encoding='utf-8'))['features']
        extra_geoms: dict[str, list[dict]] = {}
        for feature in world_features:
            p = feature['properties']; code = p.get('ISO_A2_EH') or p.get('ISO_A2')
            if code == 'TW' and 'TW' not in countries and 'CN' in countries:
                extra_geoms.setdefault('CN', []).append(feature['geometry'])
        mapped = 0
        for feature in world_features:
            p = feature['properties']; code = p.get('ISO_A2_EH') or p.get('ISO_A2')
            if code not in countries:
                continue
            geom_value = feature['geometry']
            if code in extra_geoms:
                polys = []
                for g in [geom_value, *extra_geoms[code]]:
                    if g.get('type') == 'Polygon':
                        polys.append(g['coordinates'])
                    elif g.get('type') == 'MultiPolygon':
                        polys.extend(g['coordinates'])
                geom_value = {'type': 'MultiPolygon', 'coordinates': polys}
            row = countries[code]; row.geometry, repaired = geometry(db, geom_value)
            iso3 = p.get('ADM0_A3')
            if iso3 and len(iso3) == 3 and not iso3.startswith('-'):
                row.iso3 = iso3
            row.geography_provenance = {'source': 'Natural Earth', 'url': 'https://www.naturalearthdata.com/downloads/110m-cultural-vectors/110m-admin-0-countries/',
                'license': 'Public domain', 'sha256': world_hash, 'repair_applied': repaired,
                'name_zh': p.get('NAME_ZH'), 'precision': 'country boundary, not outbreak extent'}
            mapped += 1
        country = countries.get('CN')
        if not country:
            raise ValueError('Import WHO countries before the JHU archive')
        regions = {}
        for feature in json.loads(provincial.read_text(encoding='utf-8'))['features']:
            name = feature['properties']['jhu_name']
            if name not in by_name:
                continue
            code = 'CHN-ADM1-' + name
            row = db.scalar(select(m.Region).where(m.Region.code == code))
            if not row:
                row = m.Region(name=name, code=code, country_id=country.id); db.add(row); db.flush()
            row.geometry, repaired = geometry(db, feature['geometry'])
            row.geography_provenance = {'source': citation['boundary_source'], 'url': citation['boundary_url'],
                'license': citation['boundary_license'], 'sha256': province_hash, 'repair_applied': repaired,
                'dataset_parent': 'China (as classified in JHU original archive)', 'jhu_name': name,
                'precision': 'province boundary, not case locations'}
            regions[name] = row
        if set(regions) != set(by_name):
            raise ValueError('Not every archived JHU province matched a verified boundary')
        source = db.scalar(select(m.DataSource).where(m.DataSource.name == 'JHU CSSE China provincial cumulative'))
        if not source:
            source = m.DataSource(name='JHU CSSE China provincial cumulative', url=citation['source_url'], license='CC BY 4.0; JHU CSSE attribution required')
            db.add(source); db.flush()
        source.metadata_json = {'metric': 'cumulative_cases', 'frequency': 'daily_cumulative_as_of', 'unit': 'persons',
            'start': str(dates[0][1]), 'end': str(dates[-1][1]), 'raw_sha256': digest, 'archive': True,
            'geography_definition': 'China province rows in original JHU archive; separate from WHO national statistics'}
        job = m.SyncJob(source_id=source.id, status='running', attempts=1, started_at=datetime.now(timezone.utc)); db.add(job); db.flush()
        version = db.scalar(select(m.DatasetVersion).where(m.DatasetVersion.source_id == source.id, m.DatasetVersion.sha256 == digest))
        added = 0
        if not version:
            key = 'sources/' + digest + '.csv'; path = safe_file(key); path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
            version = m.DatasetVersion(source_id=source.id, sha256=digest, storage_key=key, retrieved_at=datetime.now(timezone.utc)); db.add(version); db.flush()
            disease = db.scalar(select(m.Disease).where(m.Disease.name == 'COVID-19'))
            if not disease:
                raise ValueError('COVID-19 catalog unavailable')
            batch = []
            for name, original in by_name.items():
                for column, day in dates:
                    value = Decimal(original[column]) if original[column].strip() else None
                    if value is not None and (not value.is_finite() or value < 0 or value != value.to_integral_value()):
                        raise ValueError('Invalid provincial cumulative value')
                    batch.append({'id': m.uid(), 'disease_id': disease.id, 'country_id': country.id, 'region_id': regions[name].id,
                        'geography_key': regions[name].code, 'source_id': source.id, 'dataset_version_id': version.id,
                        'metric': 'cumulative_cases', 'value': value, 'unit': 'persons', 'period_start': day, 'period_end': day,
                        'reported_at': day, 'frequency': 'daily_cumulative_as_of', 'missing_status': 'reported' if value is not None else 'not_reported',
                        'revision': 1, 'revision_history': []})
            for start in range(0, len(batch), 1000):
                db.execute(insert(m.Observation), batch[start:start + 1000])
            added = len(batch)
        source.last_success_at = datetime.now(timezone.utc); job.status = 'succeeded'; job.rows_written = added; job.finished_at = source.last_success_at
        db.commit()
        return {'country_boundaries': mapped, 'province_boundaries': len(regions), 'new_provincial_observations': added}


if __name__ == '__main__':
    print(json.dumps(ingest()))

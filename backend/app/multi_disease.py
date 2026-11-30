"""Idempotent source-traced importers for Influenza (WHO FluNet), Mpox (WHO/OWID),
Dengue (OpenDengue V1.3), and Measles (WHO GHO)."""
import calendar
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert
from .db import SessionLocal
from . import models as m
from .dependencies import safe_file

DATA_DIR = Path(__file__).resolve().parents[2] / 'data'

SOURCES = {
    '流感': {
        'name': 'WHO FluNet weekly',
        'url': 'https://xmart-api-public.who.int/FLUMART/VIW_FNT',
        'license': 'WHO GISRS / FluNet public surveillance data',
        'metadata': {'frequency': 'weekly', 'time_basis': 'ISO reporting week', 'definition': 'laboratory-confirmed influenza positive specimens reported to WHO GISRS'},
    },
    '猴痘': {
        'name': 'WHO / OWID Mpox weekly',
        'url': 'https://raw.githubusercontent.com/owid/monkeypox/main/owid-monkeypox-data.csv',
        'license': 'CC BY 4.0 (Our World in Data / WHO Mpox global trends)',
        'metadata': {'frequency': 'weekly', 'time_basis': 'weekly sum by reporting date', 'definition': 'confirmed mpox cases and deaths aggregated to Sunday-ending weeks'},
    },
    '登革热': {
        'name': 'OpenDengue National V1.3',
        'url': 'https://github.com/OpenDengue/master-repo',
        'license': 'CC BY 4.0 (OpenDengue V1.3 National Extract)',
        'metadata': {'frequency': 'monthly', 'time_basis': 'calendar month', 'definition': 'national reported dengue cases aggregated to monthly totals (2015+)'},
    },
    '麻疹': {
        'name': 'WHO GHO Measles annual',
        'url': 'https://ghoapi.azureedge.net/api/WHS3_62',
        'license': 'WHO Global Health Observatory (WHS3_62) public data',
        'metadata': {'frequency': 'annual', 'time_basis': 'reporting year', 'definition': 'annual reported measles cases by country (2000+)'},
    },
}


def build_iso3_map(db):
    countries = {c.iso2: c for c in db.scalars(select(m.Country))}
    iso3_to_country = {c.iso3: c for c in countries.values() if c.iso3}
    world_path = DATA_DIR / 'countries.geojson'
    if world_path.exists():
        for f in json.loads(world_path.read_text(encoding='utf-8'))['features']:
            p = f['properties']
            iso2 = p.get('ISO_A2_EH') or p.get('ISO_A2')
            iso3 = p.get('ADM0_A3') or p.get('ISO_A3_EH') or p.get('ISO_A3')
            if iso3 and iso2 in countries and iso3 not in iso3_to_country:
                iso3_to_country[iso3] = countries[iso2]
    # Common WHO/OWID ISO-3 aliases
    aliases = {'TWN': 'CN', 'HKG': 'CN', 'MAC': 'CN', 'PSE': 'PS', 'XKX': 'XK', 'SDS': 'SS', 'SSD': 'SS', 'ROU': 'RO', 'COD': 'CD', 'SRB': 'RS'}
    for k, v in aliases.items():
        if k not in iso3_to_country and v in countries:
            iso3_to_country[k] = countries[v]
    return countries, iso3_to_country


def ensure_disease(db, name, name_en, disease_type='viral', transmission=None):
    row = db.scalar(select(m.Disease).where(m.Disease.name == name))
    if not row:
        row = m.Disease(name=name, name_en=name_en, disease_type=disease_type, transmission=transmission or ['respiratory'])
        db.add(row)
        db.flush()
    return row


def ensure_source_version(db, disease_name, raw_bytes, ext):
    cfg = SOURCES[disease_name]
    digest = hashlib.sha256(raw_bytes).hexdigest()
    source = db.scalar(select(m.DataSource).where(m.DataSource.name == cfg['name']))
    if not source:
        source = m.DataSource(name=cfg['name'], url=cfg['url'], license=cfg['license'], metadata_json=cfg['metadata'])
        db.add(source)
        db.flush()
    version = db.scalar(select(m.DatasetVersion).where(m.DatasetVersion.source_id == source.id, m.DatasetVersion.sha256 == digest))
    if version:
        return source, version, False
    key = f'sources/{digest}.{ext}'
    target = safe_file(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw_bytes)
    version = m.DatasetVersion(source_id=source.id, sha256=digest, storage_key=key, retrieved_at=datetime.now(timezone.utc))
    db.add(version)
    db.flush()
    return source, version, True


def commit_batch(db, source, batch):
    db.execute(delete(m.Observation).where(m.Observation.source_id == source.id))
    for i in range(0, len(batch), 2000):
        db.execute(insert(m.Observation), batch[i:i + 2000])
    now = datetime.now(timezone.utc)
    source.last_success_at = now
    job = m.SyncJob(source_id=source.id, status='succeeded', attempts=1, rows_written=len(batch), started_at=now, finished_at=now)
    db.add(job)
    db.commit()
    return len(batch)


def sunday_of(d: date) -> date:
    return d + timedelta(days=(6 - d.weekday()))


def ingest_influenza(db, iso3_map):
    path = DATA_DIR / 'WHO-FluNet-weekly.json'
    raw = path.read_bytes()
    source, version, is_new = ensure_source_version(db, '流感', raw, 'json')
    if not is_new:
        return 0
    disease = ensure_disease(db, '流感', 'Influenza', 'viral', ['respiratory'])
    rows = json.loads(raw.decode('utf-8'))
    agg = defaultdict(int)
    for r in rows:
        iso3 = (r.get('COUNTRY_CODE') or '').strip().upper()
        country = iso3_map.get(iso3)
        if not country:
            continue
        start_s = (r.get('ISO_WEEKSTARTDATE') or '')[:10]
        val = r.get('INF_ALL')
        if not start_s or val is None:
            continue
        try:
            d = date.fromisoformat(start_s)
            v = int(round(float(val)))
        except (ValueError, TypeError):
            continue
        if v <= 0:
            continue
        end = sunday_of(d)
        # Keep max across overlapping sentinel/non-sentinel streams per country-week to avoid double-counting
        key = (country.iso2, end)
        if v > agg[key]:
            agg[key] = v
    countries = {c.iso2: c for c in iso3_map.values()}
    batch = []
    for (iso2, end), val in sorted(agg.items()):
        c = countries[iso2]
        batch.append({
            'id': m.uid(), 'disease_id': disease.id, 'country_id': c.id, 'region_id': None,
            'geography_key': iso2, 'source_id': source.id, 'dataset_version_id': version.id,
            'metric': 'new_cases', 'value': Decimal(val), 'unit': 'positive specimens/week',
            'period_start': end - timedelta(days=6), 'period_end': end, 'reported_at': end,
            'frequency': 'weekly_reported', 'missing_status': 'reported', 'revision': 1, 'revision_history': [],
        })
    return commit_batch(db, source, batch)


def ingest_mpox(db, iso3_map):
    path = DATA_DIR / 'OWID-mpox.csv'
    raw = path.read_bytes()
    source, version, is_new = ensure_source_version(db, '猴痘', raw, 'csv')
    if not is_new:
        return 0
    disease = ensure_disease(db, '猴痘', 'Mpox', 'viral', ['contact', 'droplet'])
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    cases = defaultdict(int)
    deaths = defaultdict(int)
    for r in reader:
        iso3 = (r.get('iso_code') or '').strip().upper()
        country = iso3_map.get(iso3)
        if not country:
            continue
        ds = (r.get('date') or '').strip()
        if not ds:
            continue
        try:
            end = sunday_of(date.fromisoformat(ds))
        except ValueError:
            continue
        nc = r.get('new_cases', '').strip()
        nd = r.get('new_deaths', '').strip()
        if nc:
            v = int(round(float(nc)))
            if v > 0:
                cases[(country.iso2, end)] += v
        if nd:
            v = int(round(float(nd)))
            if v > 0:
                deaths[(country.iso2, end)] += v
    countries = {c.iso2: c for c in iso3_map.values()}
    batch = []
    for metric, store in (('new_cases', cases), ('new_deaths', deaths)):
        for (iso2, end), val in sorted(store.items()):
            c = countries[iso2]
            batch.append({
                'id': m.uid(), 'disease_id': disease.id, 'country_id': c.id, 'region_id': None,
                'geography_key': iso2, 'source_id': source.id, 'dataset_version_id': version.id,
                'metric': metric, 'value': Decimal(val), 'unit': 'persons/week',
                'period_start': end - timedelta(days=6), 'period_end': end, 'reported_at': end,
                'frequency': 'weekly_reported', 'missing_status': 'reported', 'revision': 1, 'revision_history': [],
            })
    return commit_batch(db, source, batch)


def ingest_dengue(db, iso3_map):
    path = DATA_DIR / 'OpenDengue-national-V1.3.csv'
    raw = path.read_bytes()
    source, version, is_new = ensure_source_version(db, '登革热', raw, 'csv')
    if not is_new:
        return 0
    disease = ensure_disease(db, '登革热', 'Dengue', 'viral', ['vector'])
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    monthly = defaultdict(float)
    annual = defaultdict(float)
    has_subannual = set()
    for r in reader:
        iso3 = (r.get('ISO_A0') or '').strip().upper()
        country = iso3_map.get(iso3)
        if not country:
            continue
        try:
            yr = int(r.get('Year') or 0)
            val = float(r.get('dengue_total') or 0)
        except ValueError:
            continue
        if yr < 2015 or val <= 0:
            continue
        tres = (r.get('T_res') or '').strip()
        end_s = (r.get('calendar_end_date') or '')[:10]
        if tres in ('Month', 'Week') and end_s:
            try:
                d = date.fromisoformat(end_s)
            except ValueError:
                continue
            last_day = calendar.monthrange(d.year, d.month)[1]
            mend = date(d.year, d.month, last_day)
            monthly[(country.iso2, mend)] += val
            has_subannual.add((country.iso2, d.year))
        elif tres == 'Year':
            annual[(country.iso2, yr)] += val
    # For country-years that only have annual totals, place on Dec 31
    for (iso2, yr), val in annual.items():
        if (iso2, yr) not in has_subannual:
            monthly[(iso2, date(yr, 12, 31))] += val
    countries = {c.iso2: c for c in iso3_map.values()}
    batch = []
    for (iso2, end), val in sorted(monthly.items()):
        iv = int(round(val))
        if iv <= 0:
            continue
        c = countries[iso2]
        batch.append({
            'id': m.uid(), 'disease_id': disease.id, 'country_id': c.id, 'region_id': None,
            'geography_key': iso2, 'source_id': source.id, 'dataset_version_id': version.id,
            'metric': 'new_cases', 'value': Decimal(iv), 'unit': 'persons/month',
            'period_start': date(end.year, end.month, 1), 'period_end': end, 'reported_at': end,
            'frequency': 'monthly_reported', 'missing_status': 'reported', 'revision': 1, 'revision_history': [],
        })
    return commit_batch(db, source, batch)


def ingest_measles(db, iso3_map):
    path = DATA_DIR / 'WHO-GHO-measles.json'
    raw = path.read_bytes()
    source, version, is_new = ensure_source_version(db, '麻疹', raw, 'json')
    if not is_new:
        return 0
    disease = ensure_disease(db, '麻疹', 'Measles', 'viral', ['respiratory'])
    rows = json.loads(raw.decode('utf-8')).get('value', [])
    agg = {}
    for r in rows:
        if r.get('SpatialDimType') != 'COUNTRY':
            continue
        iso3 = (r.get('SpatialDim') or '').strip().upper()
        country = iso3_map.get(iso3)
        if not country:
            continue
        yr = r.get('TimeDim')
        val = r.get('NumericValue')
        if yr is None or val is None:
            continue
        try:
            y = int(yr)
            v = int(round(float(val)))
        except (ValueError, TypeError):
            continue
        if y < 2000 or v <= 0:
            continue
        agg[(country.iso2, date(y, 12, 31))] = v
    countries = {c.iso2: c for c in iso3_map.values()}
    batch = []
    for (iso2, end), val in sorted(agg.items()):
        c = countries[iso2]
        batch.append({
            'id': m.uid(), 'disease_id': disease.id, 'country_id': c.id, 'region_id': None,
            'geography_key': iso2, 'source_id': source.id, 'dataset_version_id': version.id,
            'metric': 'new_cases', 'value': Decimal(val), 'unit': 'persons/year',
            'period_start': date(end.year, 1, 1), 'period_end': end, 'reported_at': end,
            'frequency': 'annual_reported', 'missing_status': 'reported', 'revision': 1, 'revision_history': [],
        })
    return commit_batch(db, source, batch)


def ingest_all():
    with SessionLocal() as db:
        _, iso3_map = build_iso3_map(db)
        return {
            '流感': ingest_influenza(db, iso3_map),
            '猴痘': ingest_mpox(db, iso3_map),
            '登革热': ingest_dengue(db, iso3_map),
            '麻疹': ingest_measles(db, iso3_map),
        }


if __name__ == '__main__':
    print(json.dumps(ingest_all(), ensure_ascii=False))

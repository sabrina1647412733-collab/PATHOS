"""Public projections of verified sources; private researcher records stay protected."""
import json
from datetime import date, datetime, time, timedelta, timezone
from fastapi import APIRouter, Query, HTTPException
from sqlalchemy import select, func
from .dependencies import DB
from . import models as m
router = APIRouter(prefix='/api/atlas', tags=['atlas verified sources'])


@router.get('/countries.geojson')
def countries(db: DB):
    features = []
    for row, geo in db.execute(select(m.Country, func.ST_AsGeoJSON(m.Country.geometry)).where(m.Country.geometry.is_not(None))):
        features.append({'type': 'Feature', 'id': row.iso2, 'geometry': json.loads(geo), 'properties': {
            'ISO_A2_EH': row.iso2, 'ISO_A2': row.iso2, 'ADM0_A3': row.iso3, 'ADMIN': row.name,
            'NAME_ZH': row.geography_provenance.get('name_zh') or row.name, 'provenance': row.geography_provenance}})
    if not features:
        raise HTTPException(503, 'Verified country boundaries have not been imported')
    return {'type': 'FeatureCollection', 'features': features}


@router.get('/china-provinces.geojson')
def provinces(db: DB):
    rows = db.execute(select(m.Region, func.ST_AsGeoJSON(m.Region.geometry)).where(m.Region.code.startswith('CHN-ADM1-'), m.Region.geometry.is_not(None)))
    features = [{'type': 'Feature', 'id': row.id, 'geometry': json.loads(geo), 'properties': {
        'jhu_name': row.name, 'region_id': row.id, 'code': row.code, 'provenance': row.geography_provenance}} for row, geo in rows]
    if not features:
        raise HTTPException(503, 'Verified provincial boundaries have not been imported')
    return {'type': 'FeatureCollection', 'features': features}


@router.get('/source-status')
def status(db: DB):
    result = []
    names = ['WHO Disease Outbreak News', 'WHO COVID-19 weekly', 'JHU CSSE China provincial cumulative', 'WHO FluNet weekly', 'WHO / OWID Mpox weekly', 'OpenDengue National V1.3', 'WHO GHO Measles annual']
    for source in db.scalars(select(m.DataSource).where(m.DataSource.name.in_(names))):
        last = db.scalar(select(m.SyncJob).where(m.SyncJob.source_id == source.id).order_by(m.SyncJob.started_at.desc(), m.SyncJob.id).limit(1))
        result.append({'name': source.name, 'url': source.url, 'last_success_at': source.last_success_at,
            'last_job': {'status': last.status, 'attempts': last.attempts, 'finished_at': last.finished_at,
                         'rows_written': last.rows_written, 'error': last.error} if last else None,
            'metadata': source.metadata_json})
    return {'sources': result}


@router.get('/official-events')
def official_events(db: DB, day: date, days: int = Query(90, ge=1, le=366), country: str | None = None,
                    disease: str | None = None, bbox: str | None = None, limit: int = Query(100, ge=1, le=500)):
    source = db.scalar(select(m.DataSource).where(m.DataSource.name == 'WHO Disease Outbreak News'))
    start = datetime.combine(day - timedelta(days=days - 1), time.min, tzinfo=timezone.utc)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=timezone.utc)
    if not source:
        return {'reports': [], 'metadata': {'status': 'source_unavailable'}}
    q = select(m.OutbreakEvent, m.Country, m.Disease, func.ST_XMin(m.Country.geometry), func.ST_YMin(m.Country.geometry), func.ST_XMax(m.Country.geometry), func.ST_YMax(m.Country.geometry)).outerjoin(m.Country, m.Country.id == m.OutbreakEvent.country_id).outerjoin(m.Disease, m.Disease.id == m.OutbreakEvent.disease_id).where(
        m.OutbreakEvent.source_id == source.id, m.OutbreakEvent.reported_at >= start, m.OutbreakEvent.reported_at < end)
    if country:
        q = q.where(m.Country.iso2 == country)
    if disease:
        q = q.where(m.Disease.name == disease)
    if bbox:
        try:
            west, south, east, north = map(float, bbox.split(','))
            if not (-180 <= west <= 180 and -180 <= east <= 180 and -90 <= south < north <= 90):
                raise ValueError()
        except ValueError:
            raise HTTPException(422, 'Invalid WGS84 bbox')
        from sqlalchemy import or_
        envelopes = [(west, east)] if west <= east else [(west, 180), (-180, east)]
        q = q.where(or_(*(func.ST_Intersects(func.coalesce(m.OutbreakEvent.location, m.Country.geometry), func.ST_MakeEnvelope(w, south, e, north, 4326)) for w, e in envelopes)))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    reports = [{'id': event.id, 'title': event.title, 'reported_at': event.reported_at, 'source_url': event.source_url,
        'source_name': source.name, 'country': nation.name if nation else None, 'iso2': nation.iso2 if nation else None,
        'disease': illness.name if illness else None, 'country_bbox': [west,south,east,north] if west is not None else None, 'location_precision': event.location_precision,
        'location_method': event.provenance.get('location_method'), 'dataset_version_id': event.provenance.get('dataset_version_id')}
        for event, nation, illness, west, south, east, north in db.execute(q.order_by(m.OutbreakEvent.reported_at.desc(), m.OutbreakEvent.id).limit(limit))]
    return {'reports': reports, 'metadata': {'status': 'available' if source.last_success_at else 'source_unavailable',
        'last_success_at': source.last_success_at, 'start': start.date(), 'end': day, 'count': total, 'truncated': total > limit,
        'note': 'Official report publications, not exhaustive outbreaks or case counts. Country boundaries never imply measured spread.'}}

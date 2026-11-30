import json
import os
from datetime import datetime, timezone
from uuid import uuid4
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func, delete
from app import models as m
from app.db import SessionLocal
from app.main import app
from app.sync import parse_don, run_source, SOURCES


def sample():
    return {'Id': str(uuid4()), 'Title': 'Measles - France', 'UrlName': 'TEST-ONLY-DON',
            'PublicationDate': '2023-01-01T12:00:00Z', 'LastModified': '2023-01-02T12:00:00Z'}


def test_official_parser_keeps_precision_and_safe_canonical_url():
    row = sample(); row['UrlName'] = 'influenza-a-(h1n1)ｰreport'
    report = parse_don([row, row])[0]
    assert report['source_url'].startswith('https://www.who.int/emergencies/disease-outbreak-news/item/')
    assert '%EF%BD%B0' in report['source_url']
    assert len(parse_don([row, row])) == 1
    row['UrlName'] = '../../not-a-report'
    with pytest.raises(ValueError):
        parse_don([row])
    with pytest.raises(ValueError):
        parse_don([])


dbtest = pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS') != '1', reason='requires migrated PostGIS')


@dbtest
def test_real_database_sync_retry_dedup_revision_and_failure_retention(monkeypatch):
    # Synthetic fixture is isolated under a test source and cleaned, never exposed as WHO data.
    name = 'TEST ONLY DON ' + uuid4().hex
    monkeypatch.setitem(SOURCES, 'who-don', (name, SOURCES['who-don'][1], 82999))
    row = sample(); attempts = []
    def handler(request):
        attempts.append(1)
        if len(attempts) == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={'value': [row, row]})
    try:
        result = run_source('who-don', transport=httpx.MockTransport(handler), wait=lambda _: None)
        assert result['status'] == 'succeeded' and result['rows_written'] == 1
        with SessionLocal() as db:
            source = db.scalar(select(m.DataSource).where(m.DataSource.name == name)); sid = source.id
            job = db.get(m.SyncJob, result['job_id']); assert job.attempts == 2
            assert source.metadata_json['last_remote_success_at']
            from app.sync_service import due
            assert not due('who-don', 21600)
            event = db.scalar(select(m.OutbreakEvent).where(m.OutbreakEvent.source_id == sid))
            assert event.location is None and event.location_precision == 'country'
            assert event.country_id is not None and event.provenance['dataset_version_id']
        again = run_source('who-don', transport=httpx.MockTransport(handler), wait=lambda _: None)
        assert again['rows_written'] == 0
        row['Title'] = 'Measles - France'; row['LastModified'] = '2023-01-03T12:00:00Z'
        revised = run_source('who-don', transport=httpx.MockTransport(handler), wait=lambda _: None)
        assert revised['rows_written'] == 1
        with SessionLocal() as db:
            source = db.get(m.DataSource, sid); success = source.last_success_at
            event = db.scalar(select(m.OutbreakEvent).where(m.OutbreakEvent.source_id == sid))
            assert len(event.provenance['revision_history']) == 1
        failed = run_source('who-don', transport=httpx.MockTransport(lambda r: httpx.Response(500)), wait=lambda _: None)
        assert failed['status'] == 'failed'
        with SessionLocal() as db:
            assert db.get(m.SyncJob, failed['job_id']).attempts == 3
            assert db.get(m.DataSource, sid).last_success_at == success
            assert db.scalar(select(func.count()).select_from(m.OutbreakEvent).where(m.OutbreakEvent.source_id == sid)) == 1
    finally:
        with SessionLocal() as db:
            source = db.scalar(select(m.DataSource).where(m.DataSource.name == name))
            if source:
                for cls in [m.OutbreakEvent, m.SyncJob, m.DatasetVersion]:
                    db.execute(delete(cls).where(cls.source_id == source.id))
                db.delete(source); db.commit()


@dbtest
def test_who_csv_revision_missing_and_idempotency(tmp_path, monkeypatch):
    from app import covid
    name = 'TEST ONLY CSV ' + uuid4().hex
    monkeypatch.setattr(covid, 'SOURCE_NAME', name)
    file = tmp_path / 'synthetic-counts.csv'
    header = 'Date_reported,Country_code,Country,New_cases,Cumulative_cases,New_deaths,Cumulative_deaths\n'
    try:
        file.write_text(header + '2023-01-01,FR,France,5,100,0,5\n')
        assert covid.ingest(file) == 4
        assert covid.ingest(file) == 0
        file.write_text(header + '2023-01-01,FR,France,7,102,,5\n')
        assert covid.ingest(file) == 4
        with SessionLocal() as db:
            source = db.scalar(select(m.DataSource).where(m.DataSource.name == name))
            rows = {r.metric: r for r in db.scalars(select(m.Observation).where(m.Observation.source_id == source.id))}
            assert rows['new_cases'].value == 7 and rows['new_cases'].revision == 2
            assert rows['new_cases'].revision_history[0]['value'] == '5'
            assert rows['new_deaths'].value is None and rows['new_deaths'].missing_status == 'not_reported'
            assert len(rows) == 4
    finally:
        with SessionLocal() as db:
            source = db.scalar(select(m.DataSource).where(m.DataSource.name == name))
            if source:
                for cls in [m.Observation, m.SyncJob, m.DatasetVersion]:
                    db.execute(delete(cls).where(cls.source_id == source.id))
                db.delete(source); db.commit()


@dbtest
def test_geography_import_is_idempotent_and_public_atlas_reads_postgis():
    from app.geography import ingest
    result = ingest()
    assert result['country_boundaries'] >= 170 and result['province_boundaries'] == 33
    assert result['new_provincial_observations'] == 0
    client = TestClient(app)
    world = client.get('/api/atlas/countries.geojson').json()
    assert len(world['features']) >= 170
    assert next(f for f in world['features'] if f['id'] == 'CN')['properties']['provenance']['sha256']
    provinces = client.get('/api/atlas/china-provinces.geojson').json()
    assert len(provinces['features']) == 33
    report = client.get('/api/atlas/china-provinces?day=2023-01-01').json()
    assert len(report['rows']) == 33 and all(r['dataset_version_id'] for r in report['rows'])
    national = client.get('/api/atlas/country/CN?day=2023-01-01').json()
    assert all(r['region_id'] is None and r['frequency'] in ('weekly_reported', 'cumulative_as_of_week_end') for r in national['observations'])
    assert len(national['sources']) == 1 and national['sources'][0]['name'] == 'WHO COVID-19 weekly'
    with SessionLocal() as db:
        assert not db.scalar(select(func.count()).select_from(m.Region).where(m.Region.code.startswith('CHN-ADM1-'), ~func.ST_IsValid(m.Region.geometry)))


@dbtest
def test_real_official_reports_are_traceable_and_bbox_uses_country_boundary():
    client = TestClient(app)
    data = client.get('/api/atlas/official-events?day=2026-11-05&days=366&country=FR&limit=500').json()
    assert data['reports']
    assert all(r['iso2'] == 'FR' and r['location_precision'] == 'country' and r['dataset_version_id'] for r in data['reports'])
    bbox = client.get('/api/atlas/official-events?day=2026-11-05&days=366&country=FR&bbox=1,45,5,49&limit=500').json()
    assert bbox['reports']
    assert client.get('/api/atlas/official-events?day=2026-11-05&country=FR&bbox=100,20,110,30').json()['reports'] == []
    assert client.get('/api/atlas/official-events?day=2026-11-05&bbox=bad').status_code == 422
    historical = client.get('/api/atlas/official-events?day=2018-01-01').json()['reports']
    assert all('2017-10-04' <= r['reported_at'][:10] <= '2018-01-01' for r in historical)
    assert client.get('/api/atlas/official-events?day=1900-01-01').json()['reports'] == []
    with SessionLocal() as db:
        event = db.get(m.OutbreakEvent, data['reports'][0]['id'])
        assert event.location is None

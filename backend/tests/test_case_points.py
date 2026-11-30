import os
from datetime import date
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.db import SessionLocal
from app import models as m
pytestmark=pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='requires real WHO dataset')
def test_country_points_match_real_weekly_observations():
    client=TestClient(app);r=client.get('/api/atlas/case-points?day=2023-01-03');assert r.status_code==200,r.text
    data=r.json();assert data['type']=='FeatureCollection' and data['metadata']['report_week']=='2023-01-01'
    assert len({f['id'] for f in data['features']})==len(data['features'])
    cn=next(f for f in data['features'] if f['id']=='CN')
    with SessionLocal() as db:
        row=db.get(m.Observation,cn['properties']['observation_id']);assert float(row.value)==cn['properties']['value']
        assert row.period_end==date(2023,1,1)
    assert cn['properties']['location_precision']=='country'
    assert 'not outbreak coordinates' in cn['properties']['location_method']
    for f in data['features']:
        assert f['properties']['value']>0
        x,y=f['geometry']['coordinates'];assert -180<=x<=180 and -90<=y<=90

def test_no_fabricated_markers_for_missing_disease_or_dates():
    client=TestClient(app)
    assert client.get('/api/atlas/case-points?day=2018-01-01').json()['features']==[]
    assert client.get('/api/atlas/case-points?day=2023-01-01&disease=influenza').json()['features']==[]
    assert client.get('/api/atlas/case-points?day=2023-01-01&metric=made_up').status_code==422

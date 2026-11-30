import os
import pytest
from sqlalchemy import select,func
from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal
from app import models as m
from app.catalog_seed import seed
pytestmark=pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='requires migrated PostGIS')
def counts():
    with SessionLocal() as db:return tuple(db.scalar(select(func.count()).select_from(model)) for model in [m.Disease,m.Pathogen,m.Organ,m.Mechanism,m.DataSource])
def test_seed_idempotence_and_public_catalog():
    seed();before=counts();seed();assert counts()==before
    response=TestClient(app).get('/api/library');assert response.status_code==200
    rows=response.json();assert len(rows)>=5
    for name in ['COVID-19','流感','登革热','埃博拉病毒病','麻疹']:
        row=next(r for r in rows if r['name']==name)
        assert row['description'] and row['pathogens'] and row['sources']
        assert all(s['url'].startswith('https://www.who.int/') for s in row['sources'])
def test_human_evidence_and_missing_path():
    client=TestClient(app)
    data=client.get('/api/human-pathway').json();assert data['mechanisms']
    mechanism=data['mechanisms'][0]
    assert mechanism['organ']['name']=='肺' and mechanism['pathogen']['name']=='SARS-CoV-2'
    assert len(mechanism['references'])>=2
    assert {a['kind'] for a in mechanism['image_sources']}=={'reference_anatomy','functional_tissue_illustration'}
    assert all(a['license']=='CC BY 4.0' for a in mechanism['image_sources'])
    assert client.get('/api/human-pathway',params={'disease':'登革热'}).json()['mechanisms']==[]

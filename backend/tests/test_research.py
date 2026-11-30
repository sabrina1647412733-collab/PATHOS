import os,io
import numpy as np
import pytest
from app.research_compute import evaluate,simulate
from app.research import SimulationInput,ForecastInput

def test_holdout_values_never_change_predictions():
    values=np.arange(1,51,dtype=float)
    first=evaluate(values,40)
    altered=values.copy();altered[40:]*=1000
    second=evaluate(altered,40)
    assert first['ridge']==second['ridge']
    assert first['baseline']==second['baseline']==[40.]*10
    assert first['metrics']!=second['metrics']
    assert first['metrics']['baseline']['mae']==pytest.approx(5.5)

def test_missing_negative_and_short_series_rejected():
    for values in [[1.]*29+[float('nan')]+[1.]*10,[1.]*30+[-1.]+[1.]*9]:
        with pytest.raises(ValueError):evaluate(values,30)
    with pytest.raises(ValueError):evaluate([1.]*33,30)
    with pytest.raises(ValueError):ForecastInput(iso2='CN',start='2023-01-01',split='2022-01-01',end='2023-02-01')

def test_seir_population_conservation_and_no_seed():
    result=simulate(100000,20,10,0,.35,5.2,7,180)
    assert result['kind']=='simulation' and len(result['rows'])==181
    for r in result['rows']:
        assert min(r[k] for k in ['S','E','I','R'])>=0
        assert sum(r[k] for k in ['S','E','I','R'])==pytest.approx(100000,abs=1e-5)
    empty=simulate(100000,0,0,0,.35,5.2,7,30)
    assert empty['peak_infected']==0
    with pytest.raises(ValueError):SimulationInput(population=10,infected=20)

@pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='requires migrated PostGIS')
def test_real_who_forecast_seir_archive_and_exports():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.db import SessionLocal
    from app import models as m
    from sqlalchemy import select
    from PIL import Image
    client=TestClient(app);headers={'Authorization':'Bearer '+os.environ['PATHOS_API_TOKEN']}
    assert client.post('/api/research/seir',json={}).status_code==401
    r=client.post('/api/research/forecast',headers=headers,json={'iso2':'DE','start':'2021-01-03','split':'2022-10-02','end':'2023-01-01','alpha':1});assert r.status_code==201,r.text
    forecast=r.json();assert forecast['train_end']<forecast['test_start']
    assert forecast['status']=='succeeded' and forecast['metrics']['ridge']['mae']>=0
    assert forecast['parameters']['snapshot_sha256']
    r=client.post('/api/research/seir',headers=headers,json={'compare_beta':.22});assert r.status_code==201,r.text
    simulation=r.json();assert simulation['result']['kind']=='simulation' and simulation['result']['comparison']
    for kind,record in [('forecast',forecast),('simulation',simulation)]:
        base='/api/research/records/'+kind+'/'+record['id']
        assert client.get(base).status_code==401
        assert client.get(base,headers=headers).json()['id']==record['id']
        assert client.get(base+'/export?format=json',headers=headers).json()['record_kind']==kind
        csv=client.get(base+'/export?format=csv',headers=headers);assert csv.status_code==200 and 'record_kind' in csv.text
        if kind=='simulation':assert 'comparison_I' in csv.text
        png=client.get(base+'/export?format=png',headers=headers);assert png.status_code==200,png.text[:100] if png.headers.get('content-type')!='image/png' else ''
        assert Image.open(io.BytesIO(png.content)).size==(1200,675)
    archive=client.get('/api/research/archive',headers=headers).json();assert any(e['id']==forecast['id'] for e in archive)
    filtered=client.get('/api/research/archive',headers=headers,params={'kind':'forecast','q':'DE'})
    assert filtered.status_code==200 and int(filtered.headers['X-Total-Count'])>=1
    assert all(e['kind']=='forecast' and 'DE' in e['title'] for e in filtered.json())
    first=client.get('/api/research/archive?limit=1',headers=headers)
    second=client.get('/api/research/archive?limit=1&offset=1',headers=headers)
    assert first.json()[0]['id']!=second.json()[0]['id']
    assert client.get('/api/research/archive?start=1900-01-01&end=1900-01-02',headers=headers).json()==[]
    assert client.get('/api/research/archive?start=2026-11-05&end=2026-11-01',headers=headers).status_code==422
    assert client.get('/api/research/archive?q=%25',headers=headers).json()==[]
    with SessionLocal() as db:
        record=db.get(m.Simulation,simulation['id']);record.owner_id='another-owner';db.commit()
    assert not any(e['id']==simulation['id'] for e in client.get('/api/research/archive?kind=simulation',headers=headers).json())
    assert client.get('/api/research/records/simulation/'+simulation['id'],headers=headers).status_code==404
    with SessionLocal() as db:
        db.delete(db.get(m.Forecast,forecast['id']));db.delete(db.get(m.Simulation,simulation['id']));db.commit()

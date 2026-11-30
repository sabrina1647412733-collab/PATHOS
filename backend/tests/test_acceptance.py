import os, io
from uuid import uuid4
from datetime import datetime,timezone
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from app.main import app, safe_file
from app.db import SessionLocal
from app import models as m
pytestmark=pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='requires migrated PostGIS')
def test_database_api_workflow():
    client=TestClient(app);headers={'Authorization':'Bearer '+os.environ['PATHOS_API_TOKEN']};suffix=uuid4().hex[:8]
    created=[];image_file=None
    def post(path,body):
        r=client.post('/api/'+path,json=body,headers=headers);assert r.status_code==201,r.text
        data=r.json();created.append(({'diseases':m.Disease,'data-sources':m.DataSource,'countries':m.Country,'regions':m.Region,'outbreak-events':m.OutbreakEvent,'observations':m.Observation,'analysis-jobs':m.Analysis,'simulations':m.Simulation,'forecasts':m.Forecast}[path],data['id']))
        return data
    try:
        # Pick an unused two-letter test ISO code; the previous fixed T+first-hex-char
        # scheme had only 16 values and collided with leftovers from failed runs.
        with SessionLocal() as db:existing={row for row in db.scalars(select(m.Country.iso2))}
        candidates=[c for c in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ' if 'T'+c not in existing]
        assert candidates,'No unused TEST ONLY country code available'
        iso2='T'+candidates[uuid4().int % len(candidates)]
        disease=post('diseases',{'name':'TEST ONLY '+suffix})
        source=post('data-sources',{'name':'TEST ONLY '+suffix,'url':'https://example.org/test-fixture','license':'test fixture, no scientific observation'})
        country=post('countries',{'name':'TEST ONLY '+suffix,'iso2':iso2})
        region=post('regions',{'name':'TEST ONLY region','country_id':country['id'],'code':suffix})
        event=post('outbreak-events',{'title':'TEST ONLY, not a real outbreak','external_id':suffix,'source_id':source['id'],'source_url':'https://example.org/test-fixture','disease_id':disease['id'],'country_id':country['id'],'region_id':region['id'],'reported_at':'2023-01-01T00:00:00Z','location_precision':'unknown'})
        polygon={'type':'MultiPolygon','coordinates':[[[[0,0],[30,0],[30,30],[0,30],[0,0]]]]}
        assert client.put('/api/geography/countries/'+country['id'],json={'geometry':polygon},headers=headers).status_code==200
        r=client.get('/api/events.geojson',params={'disease_id':disease['id'],'country_id':country['id'],'region_id':region['id'],'bbox':'5,5,15,15','start':'2022-01-01T00:00:00Z','end':'2024-01-01T00:00:00Z'},headers=headers)
        assert r.status_code==200,r.text
        assert r.json()['features'][0]['geometry'] is None # national report is not a fake point
        with SessionLocal() as db:
            version=m.DatasetVersion(source_id=source['id'],sha256='0'*64,storage_key='test-only',retrieved_at=datetime.now(timezone.utc));db.add(version);db.commit();version_id=version.id
        created.append((m.DatasetVersion,version_id))
        observation=post('observations',{'disease_id':disease['id'],'country_id':country['id'],'geography_key':suffix,'source_id':source['id'],'dataset_version_id':version_id,'metric':'new_cases','value':None,'unit':'persons','period_start':'2023-01-01','period_end':'2023-01-07','reported_at':'2023-01-08','frequency':'weekly','missing_status':'not_reported'})
        r=client.get('/api/timeseries',params={'disease_id':disease['id']},headers=headers);assert r.status_code==200,r.text;assert r.json()[0]['value'] is None
        image=io.BytesIO();Image.new('RGB',(8,8)).save(image,format='PNG')
        r=client.post('/api/images',headers=headers,data={'source':'synthetic test fixture only','license':'test-only'},files={'file':('test.png',image.getvalue(),'image/png')});assert r.status_code==201,r.text;image_id=r.json()['id'];created.append((m.Image,image_id))
        with SessionLocal() as db:image_file=safe_file(db.get(m.Image,image_id).storage_key)
        assert client.get('/api/images/'+image_id+'/file',headers=headers).content==image.getvalue()
        analysis=post('analysis-jobs',{'image_id':image_id,'algorithm':'TEST ONLY','algorithm_version':'0','parameters':{}})
        simulation=post('simulations',{'model':'SEIR test record only','algorithm_version':'0','parameters':{'test_fixture':True}})
        forecast=post('forecasts',{'dataset_version_id':version_id,'algorithm':'TEST ONLY','algorithm_version':'0','train_start':'2020-01-01','train_end':'2021-01-01','test_start':'2021-01-02','test_end':'2022-01-01','parameters':{}})
        assert client.get('/api/forecasts/'+forecast['id'],headers=headers).status_code==200
    finally:
        # Always clean this test's own rows, in reverse creation order, never user research.
        with SessionLocal() as db:
            for model,id in reversed(created):
                row=db.get(model,id)
                if row is not None:db.delete(row);db.flush()
            db.commit()
        if image_file is not None:image_file.unlink(missing_ok=True)

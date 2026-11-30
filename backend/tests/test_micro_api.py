import os,io,json
import pytest
from PIL import Image
import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app,safe_file
from app.db import SessionLocal
from app import models as m
pytestmark=pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='requires migrated PostGIS')
def test_segmentation_exports_persistence_and_roi_validation():
    client=TestClient(app);h={'Authorization':'Bearer '+os.environ['PATHOS_API_TOKEN']}
    a=np.zeros((64,64),np.uint8);a[10:20,10:20]=255;a[40:50,40:50]=255
    raw=io.BytesIO();Image.fromarray(a).save(raw,format='PNG')
    r=client.post('/api/images',headers=h,data={'source':'synthetic test fixture only','license':'test only'},files={'file':('test.png',raw.getvalue(),'image/png')});assert r.status_code==201,r.text
    image_id=r.json()['id']
    assert client.post('/api/micro/images/'+image_id+'/segment',headers=h,json={'roi':[60,60,20,20]}).status_code==422
    r=client.post('/api/micro/images/'+image_id+'/segment',headers=h,json={'sigma':0,'watershed':False,'min_area':20});assert r.status_code==201,r.text
    result=r.json();assert result['result']['count']==2
    job_id=result['job']['id']
    assert client.get('/api/micro/jobs/'+job_id+'/reopen').status_code==401
    restored=client.get('/api/micro/jobs/'+job_id+'/reopen',headers=h)
    assert restored.status_code==200,restored.text
    assert restored.json()['result']==result['result'] and restored.json()['image']['id']==image_id
    assert any(row['job']['id']==job_id for row in client.get('/api/micro/history',headers=h).json())
    mask_response=client.get('/api/micro/jobs/'+job_id+'/mask-view',headers=h)
    assert mask_response.status_code==200
    mask=np.asarray(Image.open(io.BytesIO(mask_response.content)))
    assert set(np.unique(mask))=={0,255} and int((mask>0).sum())==200
    with SessionLocal() as db:
        job=db.get(m.Analysis,job_id);job.owner_id='another-owner';db.commit()
    assert client.get('/api/micro/jobs/'+job_id+'/reopen',headers=h).status_code==404
    assert client.get('/api/micro/jobs/'+job_id+'/mask-view',headers=h).status_code==404
    with SessionLocal() as db:
        job=db.get(m.Analysis,job_id);job.owner_id='local-researcher';db.commit()
        artifact=db.get(m.Artifact,result['artifacts']['result.json']);saved_path=safe_file(artifact.storage_key)
        original_path=safe_file(db.get(m.Image,image_id).storage_key)
    for path in (saved_path,original_path):
        intact=path.read_bytes()
        try:
            path.write_bytes(b'corrupted test fixture')
            assert client.get('/api/micro/jobs/'+job_id+'/reopen',headers=h).status_code==409
        finally:
            path.write_bytes(intact)
    for name,id in result['artifacts'].items():
        assert client.get('/api/micro/artifacts/'+id).status_code==401
        download=client.get('/api/micro/artifacts/'+id,headers=h);assert download.status_code==200
        if name=='objects.csv':assert len(download.text.splitlines())==3
        if name=='result.json':assert download.json()['evaluation'] is None
    with SessionLocal() as db:
        saved=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==result['job']['id']))
        assert saved.statistics['count']==2 and saved.evaluation is None and saved.area_unit=='px2'
        db.delete(saved);db.flush()
        paths=[]
        for id in result['artifacts'].values():
            row=db.get(m.Artifact,id);paths.append(safe_file(row.storage_key));db.delete(row)
        db.flush();db.delete(db.get(m.Analysis,result['job']['id']));db.flush()
        row=db.get(m.Image,image_id);paths.append(safe_file(row.storage_key));db.delete(row);db.commit()
        for path in paths:path.unlink(missing_ok=True)


def test_tiff_native_preview_is_display_only_and_preserves_source():
    client=TestClient(app);h={'Authorization':'Bearer '+os.environ['PATHOS_API_TOKEN']}
    values=(np.arange(256,dtype=np.uint16).reshape(16,16)*257)
    raw=io.BytesIO();Image.fromarray(values).save(raw,format='TIFF')
    r=client.post('/api/images',headers=h,data={'source':'synthetic uint16 test fixture','license':'test only'},files={'file':('fixture.tif',raw.getvalue(),'image/tiff')})
    assert r.status_code==201,r.text
    image_id=r.json()['id']
    try:
        assert client.get('/api/micro/images/'+image_id+'/preview').status_code==401
        preview=client.get('/api/micro/images/'+image_id+'/preview',headers=h)
        assert preview.status_code==200,preview.text
        with Image.open(io.BytesIO(preview.content)) as image:
            assert image.size==(16,16)
            displayed=np.asarray(image);assert displayed.min()==0 and displayed.max()==255
        original=client.get('/api/images/'+image_id+'/file',headers=h).content
        assert original==raw.getvalue()
    finally:
        with SessionLocal() as db:
            row=db.get(m.Image,image_id);path=safe_file(row.storage_key);db.delete(row);db.commit();path.unlink(missing_ok=True)

from fastapi.testclient import TestClient
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql
from app.main import app, safe_file
from app.db import Base
from app import models
import pytest
client=TestClient(app)
def test_health():
    assert client.get('/api/health').json()['status']=='ok'
def test_auth_disabled_by_default(monkeypatch):
    monkeypatch.delenv('PATHOS_API_TOKEN',raising=False)
    # With no local accounts this is 503; after first-run bootstrap it is 401.
    assert client.get('/api/projects').status_code in (401,503)
def test_auth_rejects_missing_and_bad_token(monkeypatch):
    monkeypatch.setenv('PATHOS_API_TOKEN','test-only')
    assert client.get('/api/projects').status_code==401
    assert client.get('/api/projects',headers={'Authorization':'Bearer wrong'}).status_code==401
def test_auth_status_and_login_rejection():
    status=client.get('/api/auth/status')
    assert status.status_code==200 and isinstance(status.json()['needs_bootstrap'],bool)
    assert client.post('/api/auth/login',json={'username':'__missing__','password':'wrong'}).status_code==401
def test_all_tables_compile():
    assert len(Base.metadata.tables)==20
    for table in Base.metadata.sorted_tables:
        assert str(CreateTable(table).compile(dialect=postgresql.dialect()))
def test_spatial_indexes():
    table=Base.metadata.tables['outbreak_events']
    assert any('gist' in str(CreateIndex(i).compile(dialect=postgresql.dialect())).lower() for i in table.indexes)
def test_precision_and_missing_constraints():
    ddl=str(CreateTable(models.OutbreakEvent.__table__).compile(dialect=postgresql.dialect()))
    assert 'no_false_precision' in ddl
    ddl=str(CreateTable(models.Observation.__table__).compile(dialect=postgresql.dialect()))
    assert 'value IS NULL' in ddl and 'period_end >= period_start' in ddl
def test_storage_traversal():
    with pytest.raises(Exception):safe_file('../../outside')
def test_openapi():
    paths=app.openapi()['paths']
    assert '/api/timeseries' in paths and '/api/events.geojson' in paths

def test_null_required_field_rejected(monkeypatch):
    from app.db import session
    monkeypatch.setenv('PATHOS_API_TOKEN','test-only')
    app.dependency_overrides[session]=lambda: object()
    try:
        response=client.post('/api/diseases',headers={'Authorization':'Bearer test-only'},json={'name':'test','transmission':None})
        assert response.status_code==422
    finally:app.dependency_overrides.clear()
def test_geometry_country_cannot_be_point(monkeypatch):
    from app.db import session
    monkeypatch.setenv('PATHOS_API_TOKEN','test-only')
    class Fake:
        def get(self,*args):return object()
    app.dependency_overrides[session]=lambda: Fake()
    try:
        response=client.put('/api/geography/countries/example',headers={'Authorization':'Bearer test-only'},json={'geometry':{'type':'Point','coordinates':[0,0]}})
        assert response.status_code==422
    finally:app.dependency_overrides.clear()
def test_upload_content_mismatch_rejected(monkeypatch):
    import io
    from PIL import Image
    from app.db import session
    monkeypatch.setenv('PATHOS_API_TOKEN','test-only')
    app.dependency_overrides[session]=lambda: object()
    image=io.BytesIO();Image.new('RGB',(2,2)).save(image,format='PNG')
    try:
        response=client.post('/api/images',headers={'Authorization':'Bearer test-only'},data={'source':'local synthetic validation fixture','license':'test-only'},files={'file':('../../bad.jpg',image.getvalue(),'image/jpeg')})
        assert response.status_code==422
    finally:app.dependency_overrides.clear()

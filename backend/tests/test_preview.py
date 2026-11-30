from fastapi.testclient import TestClient
from app.preview import app,DIST
import pytest
pytestmark=pytest.mark.skipif(not (DIST/'index.html').exists(),reason='Run frontend production build first')
def test_production_esm_mime_and_spa_fallback():
    client=TestClient(app)
    for filename in ['maplibre-gl-worker.mjs','maplibre-gl-shared.mjs']:
        r=client.get('/'+filename)
        assert r.status_code==200 and r.headers['content-type'].startswith('application/javascript')
    geojson=client.get('/settlements.geojson')
    assert geojson.status_code==200 and geojson.headers['content-type'].startswith('application/geo+json')
    assert client.get('/human').status_code==200
    assert client.get('/missing.png').status_code==404
    assert client.get('/api/missing-endpoint').status_code==404
    assert client.get('/.env').status_code==404

def test_lossless_model_transport_negotiates_gzip_and_preserves_original_bytes():
    client=TestClient(app)
    import hashlib
    for name in ('body.glb','lungs.glb'):
        raw=(DIST/'anatomy'/name).read_bytes()
        compressed=client.get('/anatomy/'+name,headers={'Accept-Encoding':'gzip'})
        assert compressed.headers['Content-Encoding']=='gzip'
        assert compressed.headers['Vary']=='Accept-Encoding'
        assert len(compressed.content)==len(raw) and hashlib.sha256(compressed.content).digest()==hashlib.sha256(raw).digest()
        original=client.get('/anatomy/'+name,headers={'Accept-Encoding':'gzip;q=0, identity'})
        assert 'Content-Encoding' not in original.headers and original.content==raw

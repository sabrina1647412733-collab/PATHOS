"""Read-only smoke checks against the running local production preview."""
from pathlib import Path
import sys,json,os,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'backend'))
from app import db
import httpx
paths=['/','/diseases','/human','/micro','/studio','/archive','/api/health/database','/api/library','/api/human-pathway?disease=COVID-19','/api/atlas/availability','/api/atlas/country/CN?day=2023-01-01','/api/atlas/china-provinces?day=2023-01-01','/api/atlas/countries.geojson','/api/atlas/china-provinces.geojson','/api/atlas/source-status','/api/atlas/official-events?day=2022-12-01','/human-mitosis.png','/anatomy/body.glb','/anatomy/lungs.glb','/anatomy/alveolus.svg','/maplibre-gl-worker.mjs?v=6.16.0']
paths+=['/pathogens/'+pid+'.jpg' for pid in ('23354','10073','12493','23186','10707')]
report={}
with httpx.Client(base_url='http://127.0.0.1:5180',timeout=30,trust_env=False) as client:
    for path in paths:
        r=client.get(path);assert r.status_code==200,(path,r.status_code)
        report[path]={'status':r.status_code,'decoded_bytes':len(r.content),'content_type':r.headers.get('content-type'),'content_encoding':r.headers.get('content-encoding')}
        if path.endswith('.glb'):
            raw=(ROOT/'frontend/public'/path.lstrip('/')).read_bytes()
            assert hashlib.sha256(r.content).digest()==hashlib.sha256(raw).digest()
            assert r.headers.get('Content-Encoding')=='gzip'
    for path in ('/api/research/archive?kind=microscopy','/api/micro/history'):
        r=client.get(path,headers={'Authorization':'Bearer '+os.environ['PATHOS_API_TOKEN']});assert r.status_code==200
        report[path]={'status':r.status_code,'records':len(r.json())}
        assert client.get(path).status_code==401
    for path in ('/missing.png','/api/missing-endpoint','/.env'):
        assert client.get(path).status_code==404
    worker=report['/maplibre-gl-worker.mjs?v=6.16.0'];assert worker['content_type'].startswith('application/javascript')
(ROOT/'docs/production-smoke.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'positive_checks':len(report),'negative_checks':5,'passed':True}))

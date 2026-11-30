"""Package the reviewed UI snapshot, excluding runtime, secrets and uploads."""
from pathlib import Path
import hashlib,json,zipfile,argparse
from datetime import date
parser=argparse.ArgumentParser();parser.add_argument("--date",default=date.today().isoformat());args=parser.parse_args();release_date=date.fromisoformat(args.date).isoformat();release_label=release_date.replace("-","")
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'releases';OUT.mkdir(exist_ok=True)
files=[ROOT/'交付说明.md']
for folder in ['frontend/src','frontend/scripts','frontend/tests','frontend/public','frontend/dist','backend/app','backend/migrations','backend/tests','data','docs/ui-review','docs/paper']:
    files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc')
for name in ['frontend/package.json','frontend/package-lock.json','frontend/tsconfig.json','frontend/index.html','frontend/vite.config.ts','frontend/Dockerfile','frontend/nginx.conf','frontend/.dockerignore','backend/requirements.txt','backend/Dockerfile','backend/.dockerignore','backend/alembic.ini','compose.yaml','.env.production.example','.gitignore','README.md','PROGRESS.md','docs/DEPLOYMENT.md','docs/DEPLOY-HANDOVER-20261107.md','docs/交付文档-20261107.md','docs/FIX-RED-DOT-OFFLINE-20261107.md','docs/red-dot-offline-verification.json','docs/UI-REVAMP-20261107.md','docs/AUTH-20261108.md','docs/QA-20261108.md','docs/RESEARCH-EVALUATION-20261108.md','docs/SERVER-DEPLOY-20261108.md','docs/UI_REDESIGN.md','docs/MASTER_EXECUTION_PLAN.md','docs/UX_REWORK_PLAN.md','docs/THIRD_PARTY.md','docs/RESEARCH_METHODS.md','docs/PREDEPLOY.json','docs/production-smoke.json','docs/native-restore-validation.json','docs/atlas-motion-validation.json','scripts/build_settlements.py','scripts/build_world_texture.py','scripts/Start-PATHOS.ps1','scripts/package_release.py','scripts/Deploy-PATHOS-Server.ps1','scripts/verify_native_restore.py','scripts/verify_http.py','scripts/verify_atlas_offline.js']:
    files.append(ROOT/name)
secrets=[]
if (ROOT/'.env').exists():
    for line in (ROOT/'.env').read_text().splitlines():
        if line.startswith(('PATHOS_API_TOKEN=','DATABASE_URL=')):secrets.append(line.split('=',1)[1].encode())
entries=[]
for path in sorted(set(files)):
    content=path.read_bytes()
    if any(secret in content for secret in secrets):raise RuntimeError('Credential detected; packaging aborted')
    entries.append({'path':path.relative_to(ROOT).as_posix(),'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()})
manifest={'date':release_date,'scope':'Local source/data/UI checkpoint including continuous playback; incomplete product items documented; not production deployment','formal_deployment_ready':False,'files':entries}
archive=OUT/f'PATHOS-LOCAL-REVIEW-{release_label}.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for e in entries:z.write(ROOT/e['path'],e['path'])
    z.writestr('RELEASE_MANIFEST.json',json.dumps(manifest,indent=2))
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:raise RuntimeError('ZIP validation failed')
    assert '.env' not in z.namelist()
manifest_path=OUT/f'PATHOS-LOCAL-REVIEW-{release_label}.manifest.json';manifest_path.write_text(json.dumps(manifest,indent=2))
(OUT/f'PATHOS-LOCAL-REVIEW-{release_label}.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
print('Validated source/data package:',archive)
print('Files:',len(entries),'Archive bytes:',archive.stat().st_size)

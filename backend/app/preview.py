"""Local production-build review server, bound to loopback by the launcher."""
from pathlib import Path
from fastapi import HTTPException,Request
from fastapi.responses import FileResponse
from .main import app
DIST=Path(__file__).resolve().parents[2]/'frontend'/'dist'
@app.get('/{path:path}',include_in_schema=False)
def static_preview(path:str,request:Request):
    if path.startswith('api/') or path=='api':raise HTTPException(404,'Unknown API endpoint')
    target=(DIST/path).resolve()
    if not target.is_relative_to(DIST.resolve()):raise HTTPException(404)
    if target.is_file():
        if target.suffix=='.glb':
            encodings={}
            for item in request.headers.get('accept-encoding','').lower().split(','):
                parts=item.strip().split(';');quality=1.
                for parameter in parts[1:]:
                    if parameter.strip().startswith('q='):
                        try:quality=float(parameter.strip()[2:])
                        except ValueError:quality=0.
                encodings[parts[0].strip()]=quality
            compressed=target.with_suffix('.glb.gz')
            if compressed.is_file() and encodings.get('gzip',encodings.get('*',0))>0:
                return FileResponse(compressed,media_type='model/gltf-binary',headers={'Content-Encoding':'gzip','Vary':'Accept-Encoding'})
            return FileResponse(target,media_type='model/gltf-binary',headers={'Vary':'Accept-Encoding'})
        media={'.js':'application/javascript','.mjs':'application/javascript','.geojson':'application/geo+json','.json':'application/json'}
        return FileResponse(target,media_type=media.get(target.suffix))
    if '.' in Path(path).name:raise HTTPException(404,'Asset not found')
    return FileResponse(DIST/'index.html',headers={'Cache-Control':'no-cache'})

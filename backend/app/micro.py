import io,json,sys,subprocess,hashlib,threading,zipfile
from datetime import datetime,timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4
from fastapi import APIRouter,File,HTTPException,Query,UploadFile
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select
from .dependencies import DB,Owner,out,safe_file
from . import models as m
router=APIRouter(prefix='/api/micro',tags=['microscopy'])
lock=threading.BoundedSemaphore(1)
class Parameters(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    sigma:float=Field(1,ge=0,le=5)
    min_area:int=Field(30,ge=3,le=100000)
    min_distance:int=Field(7,ge=1,le=100)
    invert:bool=False
    watershed:bool=True
    method:Literal['otsu','sauvola','sobel_watershed']='otsu'
    threshold:float|None=Field(None,ge=0,le=1)
    roi:tuple[Annotated[int,Field(ge=0)],Annotated[int,Field(ge=0)],Annotated[int,Field(gt=0)],Annotated[int,Field(gt=0)]]|None=None
@router.post('/images/{image_id}/segment',status_code=201)
def analyze(image_id:str,parameters:Parameters,db:DB,who:Owner):
    image=db.get(m.Image,image_id)
    if not image or image.owner_id!=who:raise HTTPException(404,'Image not found')
    if parameters.roi:
        x,y,w,h=parameters.roi
        if x+w>image.width_px or y+h>image.height_px:raise HTTPException(422,'ROI outside image')
    else:w,h=image.width_px,image.height_px
    if w*h>4_000_000:raise HTTPException(422,'Choose an ROI no larger than 4 million pixels')
    if not lock.acquire(blocking=False):raise HTTPException(429,'One analysis at a time; retry later')
    algo_names={'otsu':'Otsu + morphology + optional watershed','sauvola':'Sauvola local adaptive + morphology + optional watershed','sobel_watershed':'Otsu markers + Sobel gradient watershed'}
    job=m.Analysis(owner_id=who,image_id=image.id,algorithm=algo_names.get(parameters.method,algo_names['otsu']),algorithm_version='micro-seg-1.1',parameters=parameters.model_dump(mode='json'),status='running',started_at=datetime.now(timezone.utc));db.add(job)
    directory=None
    try:
        db.commit();db.refresh(job);directory=safe_file('analysis/'+job.id);directory.mkdir(parents=True,exist_ok=True)
        paramfile=directory/'parameters.json';paramfile.write_text(json.dumps(job.parameters))
        completed=subprocess.run([sys.executable,'-m','app.segment_worker',str(safe_file(image.storage_key)),str(directory),str(paramfile)],timeout=45,capture_output=True,cwd=Path(__file__).resolve().parents[1])
        if completed.returncode:raise ValueError('Segmentation worker could not process this image')
        result=json.loads((directory/'result.json').read_text(encoding='utf-8'));artifacts={}
        for filename,mime in [('labels.png','image/png'),('overlay.png','image/png'),('objects.csv','text/csv'),('result.json','application/json')]:
            path=directory/filename;data=path.read_bytes();artifact=m.Artifact(owner_id=who,storage_key='analysis/'+job.id+'/'+filename,sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data),mime_type=mime,kind=filename,provenance={'job_id':job.id,'image_id':image.id,'image_sha256':image.sha256,'parameters':job.parameters,'algorithm_version':job.algorithm_version});db.add(artifact);db.flush();artifacts[filename]=artifact.id
        saved=m.Segmentation(owner_id=who,job_id=job.id,mask_artifact_id=artifacts['labels.png'],statistics={k:v for k,v in result.items() if k!='objects'},area_unit='px2');db.add(saved);job.status='succeeded';job.finished_at=datetime.now(timezone.utc);db.commit()
        return {'job':out(job),'result':result,'artifacts':artifacts}
    except Exception as exc:
        db.rollback()
        if job.id:
            job=db.get(m.Analysis,job.id)
            if job:job.status='failed';job.error='Analysis timed out' if isinstance(exc,subprocess.TimeoutExpired) else 'Analysis failed';job.finished_at=datetime.now(timezone.utc);db.commit()
        raise HTTPException(422,'Analysis failed or exceeded time limit')
    finally:lock.release()
@router.get('/artifacts/{artifact_id}')
def download(artifact_id:str,db:DB,who:Owner):
    artifact=db.get(m.Artifact,artifact_id)
    if not artifact or artifact.owner_id!=who:raise HTTPException(404,'Artifact not found')
    return FileResponse(safe_file(artifact.storage_key),media_type=artifact.mime_type,filename=artifact.kind)
@router.get('/images/{image_id}/runs')
def runs(image_id:str,db:DB,who:Owner):
    image=db.get(m.Image,image_id)
    if not image or image.owner_id!=who:raise HTTPException(404,'Image not found')
    jobs=list(db.scalars(select(m.Analysis).where(m.Analysis.image_id==image_id,m.Analysis.owner_id==who).order_by(m.Analysis.created_at.desc()).limit(30)))
    return [out(j) for j in jobs]


def owned_job(db,who,job_id):
    job=db.get(m.Analysis,job_id)
    image=db.get(m.Image,job.image_id) if job else None
    if not job or job.owner_id!=who or not image or image.owner_id!=who:
        raise HTTPException(404,'Analysis unavailable')
    return job,image


def verified_bytes(artifact):
    file=safe_file(artifact.storage_key)
    if not file.is_file() or file.stat().st_size>32*1024*1024:
        raise HTTPException(409,'Saved result file is missing or exceeds the read limit')
    raw=file.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=artifact.sha256:
        raise HTTPException(409,'Saved result integrity check failed')
    return raw


def cache_png(image,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    try:
        image.save(temporary,format='PNG')
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@router.get('/history')
def history(db:DB,who:Owner,limit:int=Query(30,ge=1,le=100),offset:int=Query(0,ge=0,le=100000)):
    rows=db.execute(select(m.Analysis,m.Image,m.Segmentation.statistics).join(m.Image,m.Image.id==m.Analysis.image_id)
        .outerjoin(m.Segmentation,m.Segmentation.job_id==m.Analysis.id)
        .where(m.Analysis.owner_id==who,m.Image.owner_id==who)
        .order_by(m.Analysis.created_at.desc(),m.Analysis.id).limit(limit).offset(offset))
    return [{'job':out(job),'image':out(image),'count':stats.get('count') if stats else None} for job,image,stats in rows]


@router.get('/jobs/{job_id}/reopen')
def reopen(job_id:str,db:DB,who:Owner):
    job,image=owned_job(db,who,job_id)
    rows=list(db.scalars(select(m.Artifact).where(m.Artifact.owner_id==who,m.Artifact.provenance['job_id'].as_string()==job.id)))
    artifacts={row.kind:row.id for row in rows};result=None;warning=None
    original=safe_file(image.storage_key)
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=image.sha256:
        raise HTTPException(409,'Original image is missing or failed integrity verification')
    saved=next((r for r in rows if r.kind=='result.json'),None)
    if saved:
        result=json.loads(verified_bytes(saved).decode('utf-8'))
        if result.get('parameters')!=job.parameters:
            raise HTTPException(409,'Saved parameters do not match the analysis record')
    elif job.status=='succeeded':
        warning='Saved result file is unavailable; original image and parameters can be restored'
    segmentation=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==job.id,m.Segmentation.owner_id==who))
    return {'job':out(job),'image':out(image),'result':result,'artifacts':artifacts,'evaluation':segmentation.evaluation if segmentation else None,'warning':warning}


@router.post('/jobs/{job_id}/evaluate')
async def evaluate(job_id:str,db:DB,who:Owner,ground_truth:UploadFile=File(...)):
    """Compare a saved prediction with an uploaded binary ground-truth mask."""
    job,image=owned_job(db,who,job_id)
    saved=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==job.id,m.Segmentation.owner_id==who))
    if not saved:raise HTTPException(409,'Run segmentation before evaluating')
    raw=await ground_truth.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:raise HTTPException(413,'Ground-truth mask exceeds 32 MiB')
    try:
        import numpy as np
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as source:
            source.seek(0)
            if source.width!=image.width_px or source.height!=image.height_px:
                raise ValueError('尺寸不一致')
            truth=(np.asarray(source.convert('L'))>0).astype('uint8')
    except Exception:
        raise HTTPException(422,'Ground-truth mask must be a valid PNG/JPEG/TIFF with the same dimensions as the image')
    roi=job.parameters.get('roi')
    if roi:
        x,y,w,h=roi
        truth=truth[y:y+h,x:x+w]
    mask_artifact=db.get(m.Artifact,saved.mask_artifact_id)
    if not mask_artifact or mask_artifact.owner_id!=who:raise HTTPException(404,'Saved segmentation mask unavailable')
    with Image.open(io.BytesIO(verified_bytes(mask_artifact))) as labels:
        predicted=(np.asarray(labels)>0).astype('uint8')
    if predicted.shape!=truth.shape:raise HTTPException(422,'Ground-truth mask dimensions do not match the analysis region')
    tp=int(np.logical_and(predicted,truth).sum()); fp=int(np.logical_and(predicted,1-truth).sum()); fn=int(np.logical_and(1-predicted,truth).sum()); tn=int(np.logical_and(1-predicted,1-truth).sum())
    total=tp+fp+fn+tn
    def ratio(a,b):return round(float(a)/b,6) if b else None
    metrics={'dice':ratio(2*tp,2*tp+fp+fn),'iou':ratio(tp,tp+fp+fn),'precision':ratio(tp,tp+fp),'recall':ratio(tp,tp+fn),'pixel_accuracy':ratio(tp+tn,total),'tp':tp,'fp':fp,'fn':fn,'tn':tn,'predicted_positive_px':tp+fp,'ground_truth_positive_px':tp+fn}
    evaluation={'metrics':metrics,'ground_truth_sha256':hashlib.sha256(raw).hexdigest(),'ground_truth_filename':ground_truth.filename or 'mask','evaluation_version':'dice-iou-v1','coordinate_frame':'ROI-local pixel coordinates' if roi else 'image pixel coordinates','evaluated_at':datetime.now(timezone.utc).isoformat(),'note':'Metrics compare the saved segmentation with the uploaded mask; they do not establish clinical validity.'}
    key='analysis/'+job.id+'/ground_truth.png';path=safe_file(key);path.parent.mkdir(parents=True,exist_ok=True);png=Image.fromarray(truth*255);png.save(path,format='PNG');png_bytes=path.read_bytes()
    artifact=m.Artifact(owner_id=who,storage_key=key,sha256=hashlib.sha256(png_bytes).hexdigest(),size_bytes=len(png_bytes),mime_type='image/png',kind='ground_truth.png',provenance={'job_id':job.id,'image_id':image.id,'evaluation_version':'dice-iou-v1'})
    db.add(artifact);db.flush();saved.evaluation=evaluation;saved.ground_truth_artifact_id=artifact.id;db.commit()
    return {'evaluation':evaluation,'ground_truth_artifact':artifact.id}


@router.get('/jobs/{job_id}/evidence')
def evidence(job_id:str,db:DB,who:Owner):
    """Download a reproducible evidence bundle for one segmentation run."""
    job,image=owned_job(db,who,job_id)
    saved=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==job.id,m.Segmentation.owner_id==who))
    rows=list(db.scalars(select(m.Artifact).where(m.Artifact.owner_id==who,m.Artifact.provenance['job_id'].as_string()==job.id)))
    original_path=safe_file(image.storage_key)
    if not original_path.is_file() or hashlib.sha256(original_path.read_bytes()).hexdigest()!=image.sha256:
        raise HTTPException(409,'Original image is missing or failed integrity verification')
    manifest={'schema_version':'pathos-micro-evidence-1.0','job':out(job),'image':out(image),'segmentation':{'statistics':saved.statistics if saved else None,'evaluation':saved.evaluation if saved else None},'files':[{'name':image.storage_key,'kind':'original','sha256':image.sha256,'bytes':image.size_bytes},*[{'name':a.storage_key,'kind':a.kind,'sha256':a.sha256,'bytes':a.size_bytes} for a in rows]],'note':'Candidate-region segmentation research export. Evaluation is only valid against the uploaded ground-truth mask; this is not clinical diagnosis.'}
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('README.txt','PATHOS microscopy evidence bundle\n\nThis bundle contains the original image, candidate-region masks, overlays, object statistics, parameters and evaluation metadata. \nIt is intended for reproducible research/teaching. It is not a clinical diagnosis or pathogen identification.\n')
        archive.writestr('evidence.json',json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False))
        archive.write(original_path,arcname='original/'+original_path.name)
        for artifact in rows:
            archive.writestr('artifacts/'+artifact.kind,verified_bytes(artifact))
    filename='micro-evidence-'+job.id+'.zip'
    return Response(buffer.getvalue(),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="'+filename+'"'})


@router.get('/jobs/{job_id}/mask-view')
def mask_view(job_id:str,db:DB,who:Owner):
    job,image=owned_job(db,who,job_id)
    saved=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==job.id,m.Segmentation.owner_id==who))
    artifact=db.get(m.Artifact,saved.mask_artifact_id) if saved else None
    if not artifact or artifact.owner_id!=who:
        raise HTTPException(404,'Saved segmentation mask unavailable')
    raw=verified_bytes(artifact)
    path=safe_file('_cache/masks/'+artifact.sha256+'.png')
    if not path.exists():
        import io
        import numpy as np
        from PIL import Image
        labels=Image.open(io.BytesIO(raw))
        if labels.width*labels.height>4_000_000:
            raise HTTPException(422,'Mask exceeds image analysis pixel limit')
        mask=(np.asarray(labels)>0).astype('uint8')*255
        cache_png(Image.fromarray(mask),path)
    return FileResponse(path,media_type='image/png',headers={'X-Preview-Kind':'binary-foreground-from-saved-labels'})


@router.get('/images/{image_id}/preview')
def image_preview(image_id:str,db:DB,who:Owner):
    image=db.get(m.Image,image_id)
    if not image or image.owner_id!=who:
        raise HTTPException(404,'Image unavailable')
    path=safe_file('_cache/previews/'+image.sha256+'.png')
    if not path.exists():
        if not lock.acquire(blocking=False):
            raise HTTPException(429,'Image processor busy; retry shortly')
        try:
            import numpy as np
            from PIL import Image
            with Image.open(safe_file(image.storage_key)) as source:
                source.seek(0)
                if source.width*source.height>25_000_000:
                    raise ValueError('Oversized image')
                if source.mode in ('I','F','I;16','I;16B','I;16L'):
                    values=np.asarray(source,dtype='float32')
                    if not np.isfinite(values).all():
                        raise ValueError('Nonfinite pixels')
                    lo=float(values.min());span=float(np.ptp(values))
                    display=Image.fromarray(((values-lo)/span*255).astype('uint8') if span else np.zeros(values.shape,dtype='uint8'))
                else:
                    display=source.convert('RGB')
                cache_png(display,path)
        except Exception:
            raise HTTPException(422,'Cannot decode a safe first-page preview')
        finally:
            lock.release()
    return FileResponse(path,media_type='image/png',headers={'X-Preview-Description':'first-page; native dimensions; high-bit grayscale normalized for display only'})

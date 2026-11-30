import os, hashlib, io, warnings
from pathlib import Path
from datetime import date, datetime
from typing import Annotated
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError, OperationalError
from pydantic import BaseModel, ConfigDict
from PIL import Image as PILImage
from . import models as m
app=FastAPI(title='PATHOS Research Persistence',version='0.2.0')
from .dependencies import DB,Owner,owner,out,safe_file,STORE
from .auth import router as auth_router
MAX_BYTES=20*1024*1024
PILImage.MAX_IMAGE_PIXELS=25_000_000

@app.exception_handler(OperationalError)
async def unavailable(request,exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=503,content={'detail':'Database unavailable; check configuration and migration'})
@app.exception_handler(IntegrityError)
async def invalid(request,exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=409,content={'detail':'Conflicting record or invalid reference/constraint'})
@app.get('/api/health')
def health(): return {'status':'ok','data_status':'database_required'}
@app.get('/api/health/database')
def db_health(db:DB): return {'postgis':db.scalar(text('SELECT PostGIS_Full_Version()'))}
# Validated CRUD inputs are derived from SQLAlchemy types; geometry is a separate GeoJSON contract.
from pydantic import create_model, Field
from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, DateTime, Date, JSON, BigInteger
PUBLIC={'diseases':m.Disease,'pathogens':m.Pathogen,'countries':m.Country,'regions':m.Region,'data-sources':m.DataSource,'human-organs':m.Organ,'infection-mechanisms':m.Mechanism,'outbreak-events':m.OutbreakEvent,'observations':m.Observation}
PRIVATE={'projects':m.Project,'analysis-jobs':m.Analysis,'segmentation-results':m.Segmentation,'forecasts':m.Forecast,'simulations':m.Simulation}
def register(resource,model,private=False):
    fields={}
    for c in model.__table__.columns:
        if c.name in ('id','created_at','owner_id','geometry','location'): continue
        typ=(int if isinstance(c.type,(Integer,BigInteger)) else Decimal if isinstance(c.type,Numeric) else datetime if isinstance(c.type,DateTime) else date if isinstance(c.type,Date) else object if isinstance(c.type,JSON) else str)
        fields[c.name]=(typ if not c.nullable else typ|None, ... if not c.nullable and c.default is None else None)
    schema=create_model(model.__name__+'Create',__config__=ConfigDict(extra='forbid'),**fields)
    def listing(db:DB, who:Owner,limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
        q=select(model)
        if private:q=q.where(model.owner_id==who)
        return [out(r) for r in db.scalars(q.order_by(model.created_at,model.id).limit(limit).offset(offset))]
    def create_record(body:schema,db:DB,who:Owner):
        values=body.model_dump(exclude_unset=True)
        for name,value in values.items():
            if value is None and not model.__table__.columns[name].nullable:raise HTTPException(422, name+' cannot be null')
        # Prevent cross-owner references even when UUIDs are known.
        for field,target in [('project_id',m.Project),('image_id',m.Image),('job_id',m.Analysis),('mask_artifact_id',m.Artifact),('ground_truth_artifact_id',m.Artifact)]:
            if values.get(field):
                ref=db.get(target,values[field])
                if not ref or ref.owner_id!=who:raise HTTPException(404,'Referenced record unavailable')
        row=model(**values,**({'owner_id':who} if private else {}));db.add(row);db.commit();db.refresh(row);return out(row)
    def read_record(record_id:str,db:DB,who:Owner):
        row=db.get(model,record_id)
        if not row or (private and row.owner_id!=who):raise HTTPException(404,'Not found')
        return out(row)
    app.add_api_route('/api/'+resource,listing,methods=['GET'],name='list_'+resource)
    app.add_api_route('/api/'+resource,create_record,methods=['POST'],status_code=201,name='create_'+resource)
    app.add_api_route('/api/'+resource+'/{record_id}',read_record,methods=['GET'],name='read_'+resource)
for key,model in PUBLIC.items():register(key,model)
for key,model in PRIVATE.items():register(key,model,True)
@app.get('/api/events.geojson')
def events(db:DB,who:Owner,disease_id:str|None=None,country_id:str|None=None,region_id:str|None=None,start:datetime|None=None,end:datetime|None=None,bbox:str|None=None,limit:int=Query(500,ge=1,le=2000)):
    q=select(m.OutbreakEvent,func.ST_AsGeoJSON(m.OutbreakEvent.location))
    for field,value in [('disease_id',disease_id),('country_id',country_id),('region_id',region_id)]:
        if value:q=q.where(getattr(m.OutbreakEvent,field)==value)
    if start:q=q.where(m.OutbreakEvent.reported_at>=start)
    if end:q=q.where(m.OutbreakEvent.reported_at<=end)
    if bbox:
        try:
            west,south,east,north=map(float,bbox.split(','))
            if not(-180<=west<=180 and -180<=east<=180 and -90<=south<north<=90):raise ValueError()
        except ValueError:raise HTTPException(422,'bbox must be west,south,east,north')
        geom=m.OutbreakEvent.location
        # Country-level reports use country polygons for filtering, never invented point locations.
        q=q.outerjoin(m.Region,m.Region.id==m.OutbreakEvent.region_id).outerjoin(m.Country,m.Country.id==m.OutbreakEvent.country_id)
        geom=func.coalesce(geom,m.Region.geometry,m.Country.geometry)
        envelopes=[func.ST_MakeEnvelope(west,south,east,north,4326)] if west<=east else [func.ST_MakeEnvelope(west,south,180,north,4326),func.ST_MakeEnvelope(-180,south,east,north,4326)]
        from sqlalchemy import or_
        q=q.where(or_(*(func.ST_Intersects(geom,e) for e in envelopes)))
    import json
    return {'type':'FeatureCollection','features':[{'type':'Feature','id':r.id,'geometry':json.loads(g) if g else None,'properties':out(r)} for r,g in db.execute(q.order_by(m.OutbreakEvent.reported_at.desc()).limit(limit))]}
@app.get('/api/timeseries')
def timeseries(db:DB,who:Owner,disease_id:str,country_id:str|None=None,region_id:str|None=None,metric:str|None=None,source_id:str|None=None,start:date|None=None,end:date|None=None,limit:int=Query(1000,ge=1,le=10000)):
    q=select(m.Observation).where(m.Observation.disease_id==disease_id)
    for field,value in [('country_id',country_id),('region_id',region_id),('metric',metric),('source_id',source_id)]:
        if value:q=q.where(getattr(m.Observation,field)==value)
    if start:q=q.where(m.Observation.period_end>=start)
    if end:q=q.where(m.Observation.period_start<=end)
    return [out(r) for r in db.scalars(q.order_by(m.Observation.period_start).limit(limit))]
@app.post('/api/images',status_code=201)
async def upload(db:DB,who:Owner,file:UploadFile=File(...),source:str=Form(...),license:str=Form(...)):
    raw=await file.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise HTTPException(413,'20 MiB maximum')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',PILImage.DecompressionBombWarning)
            image=PILImage.open(io.BytesIO(raw));fmt=image.format;width,height=image.size;image.verify()
            if fmt not in ('PNG','JPEG','TIFF') or width*height>25_000_000:raise ValueError()
            PILImage.open(io.BytesIO(raw)).load()
    except Exception:raise HTTPException(422,'Invalid or oversized PNG/JPEG/TIFF')
    mime={'PNG':'image/png','JPEG':'image/jpeg','TIFF':'image/tiff'}[fmt]
    if file.content_type!=mime:raise HTTPException(422,'MIME/content mismatch')
    key='images/'+m.uid()+'.'+fmt.lower();path=safe_file(key);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    row=m.Image(owner_id=who,storage_key=key,sha256=hashlib.sha256(raw).hexdigest(),size_bytes=len(raw),mime_type=mime,width_px=width,height_px=height,source=source,license=license)
    try:db.add(row);db.commit();db.refresh(row)
    except Exception:path.unlink(missing_ok=True);raise
    return out(row)
@app.get('/api/images/{image_id}')
def image_metadata(image_id:str,db:DB,who:Owner):
    row=db.get(m.Image,image_id)
    if not row or row.owner_id!=who:raise HTTPException(404,'Not found')
    return out(row)
@app.get('/api/images/{image_id}/file')
def image_file(image_id:str,db:DB,who:Owner):
    row=db.get(m.Image,image_id)
    if not row or row.owner_id!=who:raise HTTPException(404,'Not found')
    return FileResponse(safe_file(row.storage_key),media_type=row.mime_type)
@app.get('/api/sync-jobs')
def jobs(db:DB,who:Owner):return [out(r) for r in db.scalars(select(m.SyncJob).order_by(m.SyncJob.created_at.desc()).limit(100))]

class GeometryInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    geometry: dict
    location_precision: str | None = None
    location_source: str | None = None
@app.put('/api/geography/{resource}/{record_id}')
def set_geometry(resource:str,record_id:str,body:GeometryInput,db:DB,who:Owner):
    import json
    model={'countries':m.Country,'regions':m.Region,'events':m.OutbreakEvent}.get(resource)
    if model is None:raise HTTPException(404,'Unknown geography resource')
    row=db.get(model,record_id)
    if row is None:raise HTTPException(404,'Not found')
    expected='Point' if model is m.OutbreakEvent else 'MultiPolygon'
    if body.geometry.get('type')!=expected:raise HTTPException(422,'Expected '+expected)
    geometry=func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(body.geometry)),4326)
    try:
        if not db.scalar(select(func.ST_IsValid(geometry))):raise HTTPException(422,'Invalid geometry')
        bounds=db.execute(select(func.ST_XMin(geometry),func.ST_YMin(geometry),func.ST_XMax(geometry),func.ST_YMax(geometry))).one()
        if any(v is None for v in bounds) or not(-180<=bounds[0]<=bounds[2]<=180 and -90<=bounds[1]<=bounds[3]<=90):raise HTTPException(422,'Coordinates must be WGS84 longitude/latitude')
        if model is m.OutbreakEvent:
            if body.location_precision not in ('city','exact') or not body.location_source:raise HTTPException(422,'Point requires source-supported city/exact precision')
            row.location=geometry;row.location_precision=body.location_precision;row.location_source=body.location_source
        else:row.geometry=geometry
        db.commit()
    except HTTPException:raise
    except Exception:
        db.rollback();raise HTTPException(422,'Geometry could not be stored')
    return out(row)

@app.get('/api/atlas/country/{iso2}')
def atlas_country(iso2:str,db:DB,day:date,disease:str='COVID-19'):
    # Public read projection excludes uploads, tokens and owner research records.
    country=db.scalar(select(m.Country).where(m.Country.iso2==iso2.upper()))
    illness=db.scalar(select(m.Disease).where(m.Disease.name==disease))
    if not country or not illness:return {'status':'no_data','observations':[]}
    rows=list(db.scalars(select(m.Observation).where(m.Observation.country_id==country.id,m.Observation.disease_id==illness.id,m.Observation.region_id.is_(None),m.Observation.period_end<=day).order_by(m.Observation.period_end.desc()).limit(208)))
    source_ids={r.source_id for r in rows}
    return {'status':'available' if rows else 'no_data','country':out(country),'observations':[out(r) for r in rows],'sources':[out(r) for r in db.scalars(select(m.DataSource).where(m.DataSource.id.in_(source_ids)))]}

@app.get('/api/atlas/availability')
def atlas_availability(db:DB,disease:str='COVID-19'):
    disease_rows=db.execute(
        select(m.Disease.name,func.min(m.Observation.period_end),func.max(m.Observation.period_end),func.min(m.Observation.frequency),func.min(m.DataSource.name))
        .join(m.Observation,m.Observation.disease_id==m.Disease.id)
        .join(m.DataSource,m.DataSource.id==m.Observation.source_id)
        .where(m.Observation.region_id.is_(None))
        .group_by(m.Disease.name)
    ).all()
    metric_rows=db.execute(
        select(m.Disease.name,m.Observation.metric)
        .join(m.Observation,m.Observation.disease_id==m.Disease.id)
        .where(m.Observation.region_id.is_(None),m.Observation.metric.in_(['new_cases','new_deaths']))
        .distinct()
    ).all()
    metrics_by_disease={}
    for dname,met in metric_rows:
        metrics_by_disease.setdefault(dname,[]).append(met)
    coverage_rows=db.execute(
        select(m.Disease.name,m.Observation.period_end,func.count(func.distinct(m.Observation.country_id)).label('cnt'))
        .join(m.Observation,m.Observation.disease_id==m.Disease.id)
        .where(m.Observation.region_id.is_(None),m.Observation.metric=='new_cases',m.Observation.value>0)
        .group_by(m.Disease.name,m.Observation.period_end)
        .order_by(m.Disease.name,func.count(func.distinct(m.Observation.country_id)).desc(),m.Observation.period_end.desc())
    ).all()
    best_date={}
    for dname,pend,_cnt in coverage_rows:
        if dname not in best_date:
            best_date[dname]=pend
    diseases_meta={
        name:{'start':s,'end':e,'default_date':best_date.get(name,e),'frequency':freq or 'weekly_reported','source':src,'metrics':sorted(metrics_by_disease.get(name,['new_cases']))}
        for name,s,e,freq,src in disease_rows if s and e
    }
    selected=diseases_meta.get(disease) or diseases_meta.get('COVID-19') or {'start':None,'end':None,'frequency':'weekly_reported','source':None}
    return {'start':selected['start'],'end':selected['end'],'frequency':selected['frequency'],'source':selected.get('source'),'diseases':diseases_meta,'countries':[{'iso2':c.iso2,'name':c.name} for c in db.scalars(select(m.Country).order_by(m.Country.name))]}

@app.get('/api/library')
def library(db:DB):
    diseases=list(db.scalars(select(m.Disease).order_by(m.Disease.name)))
    result=[]
    for disease in diseases:
        agents=list(db.scalars(select(m.Pathogen).where(m.Pathogen.disease_id==disease.id)))
        source_ids={a.source_id for a in agents}
        result.append({**out(disease),'pathogens':[out(a) for a in agents],'sources':[out(r) for r in db.scalars(select(m.DataSource).where(m.DataSource.id.in_(source_ids)))]})
    return result
@app.get('/api/human-pathway')
def human_pathway(db:DB,disease:str='COVID-19'):
    illness=db.scalar(select(m.Disease).where(m.Disease.name==disease))
    if not illness:return {'disease':None,'mechanisms':[]}
    mechanisms=[]
    for row in db.scalars(select(m.Mechanism).where(m.Mechanism.disease_id==illness.id)):
        organ=db.get(m.Organ,row.organ_id);agent=db.get(m.Pathogen,row.pathogen_id) if row.pathogen_id else None
        source=db.get(m.DataSource,organ.source_id)
        mechanisms.append({**out(row),'organ':out(organ),'pathogen':out(agent) if agent else None,'anatomy_source':out(source)})
    return {'disease':out(illness),'mechanisms':mechanisms,'representation':'licensed reference anatomy and functional tissue illustrations; independent electron microscopy references, not patient-linked imaging'}

from .micro import router as micro_router
app.include_router(micro_router)

from .research import router as research_router
app.include_router(research_router)

@app.get('/api/atlas/case-points')
def case_points(db:DB,day:date,metric:str=Query('new_cases',pattern='^(new_cases|new_deaths)$'),disease:str='COVID-19'):
    import json,math
    illness=db.scalar(select(m.Disease).where(m.Disease.name==disease))
    if not illness:return {'type':'FeatureCollection','features':[],'metadata':{'status':'no_data','disease':disease}}
    base=(m.Observation.disease_id==illness.id,m.Observation.metric==metric,m.Observation.region_id.is_(None))
    report_week=db.scalar(select(func.max(m.Observation.period_end)).where(*base,m.Observation.period_end<=day))
    if not report_week:return {'type':'FeatureCollection','features':[],'metadata':{'status':'no_data','disease':disease}}
    from pathlib import Path
    anchors=Path(os.getenv('GEOGRAPHY_LABELS_PATH',str(Path(__file__).resolve().parents[2]/'data/country-labels.json')))
    if not anchors.exists():raise HTTPException(503,'Country label geography unavailable')
    geography=json.loads(anchors.read_text(encoding='utf-8'))['countries']
    features=[];unlocated=0;missing=0;nonpositive=0;source_name=None;unit='persons/week'
    for observation,country,source in db.execute(select(m.Observation,m.Country,m.DataSource).join(m.Country,m.Country.id==m.Observation.country_id).join(m.DataSource,m.DataSource.id==m.Observation.source_id).where(*base,m.Observation.period_end==report_week)):
        source_name=source.name;unit=observation.unit or unit
        if observation.value is None or observation.missing_status!='reported':missing+=1;continue
        value=float(observation.value)
        if not math.isfinite(value) or value<=0:nonpositive+=1;continue
        if country.iso2 not in geography:unlocated+=1;continue
        features.append({'type':'Feature','id':country.iso2,'geometry':{'type':'Point','coordinates':geography[country.iso2]['coordinates']},'properties':{'iso2':country.iso2,'country':country.name,'value':value,'metric':metric,'unit':unit,'period_start':str(observation.period_start),'period_end':str(observation.period_end),'source_id':source.id,'source_url':source.url,'observation_id':observation.id,'location_precision':'country','location_method':'Natural Earth cartographic label anchor; not outbreak coordinates'}})
    return {'type':'FeatureCollection','features':features,'metadata':{'status':'available','disease':disease,'metric':metric,'report_week':str(report_week),'source':source_name or 'WHO','unit':unit,'geography_source':'Natural Earth, public domain','location_precision':'country','unlocated_positive_countries':unlocated,'missing_reports':missing,'zero_or_negative_reports':nonpositive,'note':'One point per country aggregate, not city cases or individual patients; no random positions'}}

@app.get('/api/atlas/china-provinces')
def china_province_counts(db:DB,day:date,disease:str='COVID-19'):
    source=db.scalar(select(m.DataSource).where(m.DataSource.name=='JHU CSSE China provincial cumulative'))
    if not source:raise HTTPException(503,'Verified provincial dataset has not been imported')
    meta={**source.metadata_json,'source':source.name,'url':source.url,'license':source.license,'report_day':str(day),'status':'no_data','last_success_at':source.last_success_at,'note':'JHU archived daily cumulative reports, independent of WHO weekly statistics. Settlement weights are separate visual estimates, not city case locations.'}
    if disease!='COVID-19':return {'rows':[],'metadata':meta}
    q=select(m.Observation,m.Region).join(m.Region,m.Region.id==m.Observation.region_id).where(m.Observation.source_id==source.id,m.Observation.metric=='cumulative_cases',m.Observation.period_end==day)
    rows=[{'province':region.name,'region_id':region.id,'value':int(row.value) if row.value is not None else None,'period_end':str(row.period_end),'reported_at':str(row.reported_at),'unit':row.unit,'metric':'cumulative_confirmed','frequency':row.frequency,'missing_status':row.missing_status,'observation_id':row.id,'source_id':row.source_id,'dataset_version_id':row.dataset_version_id} for row,region in db.execute(q.order_by(m.Region.name))]
    meta['status']='available' if rows else 'no_data'
    return {'rows':rows,'metadata':meta}

from .atlas_data import router as atlas_data_router
app.include_router(atlas_data_router)
app.include_router(auth_router)

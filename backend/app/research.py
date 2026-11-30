import csv,io,json,hashlib,threading,math
from datetime import date,timedelta,datetime,time,timezone
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import Response
from pydantic import BaseModel,Field,ConfigDict,model_validator
from sqlalchemy import select,literal,union_all,func
from .dependencies import DB,Owner,out,safe_file
from . import models as m
from .research_compute import evaluate,simulate,VERSION
router=APIRouter(prefix='/api/research',tags=['research'])
gate=threading.BoundedSemaphore(1)
class ForecastInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    disease:str=Field('COVID-19',min_length=1,max_length=40)
    iso2:str=Field(min_length=2,max_length=2)
    start:date
    split:date
    end:date
    alpha:float=Field(1,ge=.01,le=1000)
    @model_validator(mode='after')
    def dates(self):
        if not self.start<self.split<=self.end:raise ValueError('Require start < split <= end')
        if (self.end-self.start).days>2800:raise ValueError('Maximum 400 weeks')
        return self
class SimulationInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    population:int=Field(100000,ge=1,le=1000000000)
    exposed:int=Field(20,ge=0)
    infected:int=Field(10,ge=0)
    recovered:int=Field(0,ge=0)
    beta:float=Field(.35,ge=0,le=3)
    latent_days:float=Field(5.2,ge=.5,le=60)
    infectious_days:float=Field(7,ge=.5,le=120)
    days:int=Field(180,ge=7,le=730)
    compare_beta:float|None=Field(None,ge=0,le=3)
    @model_validator(mode='after')
    def population_check(self):
        if self.exposed+self.infected+self.recovered>self.population:raise ValueError('Compartments exceed population')
        return self
@router.post('/forecast',status_code=201)
def forecast(body:ForecastInput,db:DB,who:Owner):
    country=db.scalar(select(m.Country).where(m.Country.iso2==body.iso2.upper()))
    disease=db.scalar(select(m.Disease).where(m.Disease.name==body.disease))
    if not country or not disease:raise HTTPException(422,'Selected country or disease data unavailable')
    rows=list(db.scalars(select(m.Observation).where(m.Observation.country_id==country.id,m.Observation.disease_id==disease.id,m.Observation.region_id.is_(None),m.Observation.metric=='new_cases',m.Observation.period_end>=body.start,m.Observation.period_end<=body.end).order_by(m.Observation.period_end)))
    if not rows:raise HTTPException(422,'Selected range has no weekly observations')
    source=db.get(m.DataSource,rows[0].source_id)
    if not source:raise HTTPException(422,'Data source unavailable')
    if len(rows)>400 or len(rows)<34:raise HTTPException(422,'Select 34..400 weekly observations')
    if any(r.value is None or r.missing_status!='reported' or not math.isfinite(float(r.value)) or float(r.value)<0 for r in rows):raise HTTPException(422,'Range contains missing or negative revised counts; choose a complete range. No zero filling.')
    if body.disease=='COVID-19' and any((b.period_end-a.period_end).days!=7 for a,b in zip(rows,rows[1:])):raise HTTPException(422,'Weekly series is not continuous')
    if any(r.frequency!='weekly_reported' for r in rows):raise HTTPException(422,'Forecast backtest requires weekly reported series')
    n=sum(r.period_end<body.split for r in rows)
    if not gate.acquire(blocking=False):raise HTTPException(429,'Research computation busy')
    try:
        result=evaluate([float(r.value) for r in rows],n,body.alpha)
        snapshot=[{'id':r.id,'date':str(r.period_end),'value':str(r.value),'revision':r.revision,'dataset_version_id':r.dataset_version_id} for r in rows]
        snapshot_hash=hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()
        unit_label=rows[0].unit or 'persons/week'
        if unit_label=='persons':unit_label='persons/week'
        params={**body.model_dump(mode='json'),'lags':4,'training_weeks':n,'test_weeks':len(rows)-n,'source_name':source.name,'source_url':source.url,'snapshot_sha256':snapshot_hash,'input_snapshot':snapshot,'evaluation':result['evaluation'],'paired_comparison':result.get('paired_comparison'),'paired_comparisons':result.get('paired_comparisons'),'unit':unit_label,'metric':'new_cases','dependencies':{}}
        import sklearn,numpy,scipy
        params['dependencies']={'sklearn':sklearn.__version__,'numpy':numpy.__version__,'scipy':scipy.__version__}
        predictions=[{'date':str(row.period_end),'actual':actual,'ridge':ridge,'seasonal_ridge':sea,'gbdt':gbdt,'baseline':baseline} for row,actual,ridge,sea,gbdt,baseline in zip(rows[n:],result['actual'],result['ridge'],result['seasonal_ridge'],result['gbdt'],result['baseline'])]
        record=m.Forecast(owner_id=who,dataset_version_id=rows[-1].dataset_version_id,algorithm='Ridge + Seasonal-Fourier Ridge + GBDT vs persistence baseline',algorithm_version=VERSION,train_start=rows[0].period_end,train_end=rows[n-1].period_end,test_start=rows[n].period_end,test_end=rows[-1].period_end,parameters=params,metrics=result['metrics'],predictions=predictions,status='succeeded')
        db.add(record);db.commit();db.refresh(record);return out(record)
    except ValueError as exc:raise HTTPException(422,str(exc))
    finally:gate.release()
@router.post('/seir',status_code=201)
def seir(body:SimulationInput,db:DB,who:Owner):
    if not gate.acquire(blocking=False):raise HTTPException(429,'Research computation busy')
    try:
        params=body.model_dump();comparison=params.pop('compare_beta')
        result=simulate(**params)
        if comparison is not None:result['comparison']={'beta':comparison,**simulate(**{**params,'beta':comparison})}
        record=m.Simulation(owner_id=who,model='SEIR closed homogeneous population',algorithm_version=VERSION,parameters=body.model_dump(),result=result,result_kind='simulation');db.add(record);db.commit();db.refresh(record);return out(record)
    except ValueError as exc:raise HTTPException(422,str(exc))
    finally:gate.release()
KINDS={'forecast':m.Forecast,'simulation':m.Simulation,'microscopy':m.Analysis}
def record_for(kind,id,db,who):
    model=KINDS.get(kind)
    if not model:raise HTTPException(404,'Unknown record type')
    record=db.get(model,id)
    if not record or record.owner_id!=who:raise HTTPException(404,'Record not found')
    data=out(record)
    if kind=='microscopy':
        segmentation=db.scalar(select(m.Segmentation).where(m.Segmentation.job_id==record.id,m.Segmentation.owner_id==who))
        data['segmentation']=out(segmentation) if segmentation else None
    return data
@router.get('/archive')
def archive(db:DB,who:Owner,response:Response,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0,le=100000),
            kind:str|None=Query(None,pattern='^(forecast|simulation|microscopy)$'),q:str=Query('',max_length=100),
            start:date|None=None,end:date|None=None):
    if start and end and start>end:
        raise HTTPException(422,'Start date must not follow end date')
    statements=[]
    for record_kind,model in KINDS.items():
        if kind and kind!=record_kind:continue
        title=literal('预测回测 · ')+func.coalesce(model.parameters['iso2'].as_string(),'') if record_kind=='forecast' else literal('SEIR 模拟') if record_kind=='simulation' else model.algorithm
        statement=select(literal(record_kind).label('kind'),model.id,model.created_at,title.label('title'),
            getattr(model,'status',literal('saved')).label('status'),model.algorithm_version).where(model.owner_id==who)
        if start:statement=statement.where(model.created_at>=datetime.combine(start,time.min,timezone.utc))
        if end:statement=statement.where(model.created_at<datetime.combine(end,time.min,timezone.utc)+timedelta(days=1))
        if q.strip():statement=statement.where((title+' '+model.algorithm_version).icontains(q.strip(),autoescape=True))
        statements.append(statement)
    records=union_all(*statements).subquery()
    response.headers['X-Total-Count']=str(db.scalar(select(func.count()).select_from(records)))
    rows=db.execute(select(records).order_by(records.c.created_at.desc(),records.c.id.desc(),records.c.kind).limit(limit).offset(offset)).mappings()
    return [{**row,'created_at':row['created_at'].isoformat()} for row in rows]
@router.get('/records/{kind}/{record_id}')
def read_record(kind:str,record_id:str,db:DB,who:Owner):return record_for(kind,record_id,db,who)
@router.get('/records/{kind}/{record_id}/export')
def export_record(kind:str,record_id:str,db:DB,who:Owner,format:str=Query('json',pattern='^(json|csv|png)$')):
    data=record_for(kind,record_id,db,who)
    if format=='json':return Response(json.dumps({'record_kind':kind,'record':data},ensure_ascii=False,allow_nan=False),media_type='application/json',headers={'Content-Disposition':f'attachment; filename="{kind}-{record_id}.json"'})
    if format=='png':
        if kind not in ('forecast','simulation'):raise HTTPException(422,'No curve for this record')
        import os
        os.environ.setdefault('MPLCONFIGDIR',str(safe_file('_cache/matplotlib')))
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        figure=Figure(figsize=(8,4.5),dpi=150);axes=figure.subplots()
        if kind=='forecast':
            rows=data['predictions'];x=list(range(len(rows)))
            series_cfg=[('actual','#253f48'),('baseline','#b38c50'),('ridge','#75a9a5'),('seasonal_ridge','#c97966'),('gbdt','#8c7bb5')]
            for key,color in series_cfg:
                if rows and key in rows[0]:axes.plot(x,[r[key] for r in rows],label=key,color=color)
            d_label=data.get('parameters',{}).get('disease','COVID-19')
            ticks=sorted(set([0,len(rows)//2,len(rows)-1]));axes.set_xticks(ticks,[rows[i]['date'] for i in ticks]);axes.set_title(f'{d_label} weekly series: fixed-origin holdout');axes.set_xlabel('Reporting week');axes.set_ylabel(data.get('parameters',{}).get('unit','Reported / week'))
        else:
            rows=data['result']['rows'];axes.plot([r['day'] for r in rows],[r['I'] for r in rows],label='I: base scenario',color='#b56b55')
            comparison=data['result'].get('comparison')
            if comparison:axes.plot([r['day'] for r in comparison['rows']],[r['I'] for r in comparison['rows']],label='I: comparison',color='#75a9a5')
            axes.set_title('SEIR simulation - not observed data');axes.set_xlabel('Day');axes.set_ylabel('Persons (simulated)')
        axes.grid(alpha=.2);axes.legend();figure.tight_layout();buffer=io.BytesIO();FigureCanvasAgg(figure).print_png(buffer)
        return Response(buffer.getvalue(),media_type='image/png',headers={'Content-Disposition':f'attachment; filename="{kind}-{record_id}.png"'})
    rows=data['predictions'] if kind=='forecast' else data['result']['rows'] if kind=='simulation' and data.get('result') else []
    if not rows:raise HTTPException(422,'This record has no tabular curve; use JSON')
    if kind=='simulation' and data['result'].get('comparison'):
        other=data['result']['comparison']['rows']
        rows=[{**r,**{'comparison_'+k:other[i][k] for k in ['S','E','I','R']}} for i,r in enumerate(rows)]
    output=io.StringIO();writer=csv.DictWriter(output,fieldnames=['record_kind',*rows[0].keys()]);writer.writeheader();writer.writerows({'record_kind':kind,**r} for r in rows)
    return Response(output.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="{kind}-{record_id}.csv"'})

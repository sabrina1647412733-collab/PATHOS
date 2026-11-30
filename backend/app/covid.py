"""WHO weekly reported series. Periods are reporting weeks, not symptom onset."""
import csv, io, hashlib
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal
from pathlib import Path
from sqlalchemy import select
from .db import SessionLocal
from .models import DataSource, DatasetVersion, Disease, Country, Observation, SyncJob
from .dependencies import safe_file
URL='https://srhdpeuwpubsa.blob.core.windows.net/whdh/COVID/WHO-COVID-19-global-data.csv'
SOURCE_NAME='WHO COVID-19 weekly'
FIELDS=('New_cases','Cumulative_cases','New_deaths','Cumulative_deaths')
def parse(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not set(('Date_reported','Country_code','Country',*FIELDS)).issubset(reader.fieldnames or []):raise ValueError('WHO schema changed')
    seen=set()
    for row in reader:
        end=date.fromisoformat(row['Date_reported'])
        # Official weekly download is Sunday-labelled; reject a changed daily feed.
        if end.weekday()!=6:raise ValueError('Expected weekly Sunday reporting labels')
        code=row['Country_code']
        if not code or len(code)!=2:continue
        key=(code,end)
        if key in seen:raise ValueError('Duplicate country-week')
        seen.add(key)
        for field in FIELDS:
            value=Decimal(row[field]) if row[field].strip() else None
            if value is not None and (not value.is_finite() or value!=value.to_integral_value()):raise ValueError('Invalid count')
            cumulative=field.startswith('Cumulative')
            yield dict(code=code,name=row['Country'],metric=field.lower(),value=value,period_start=end if cumulative else end-timedelta(days=6),period_end=end,reported_at=end,frequency='cumulative_as_of_week_end' if cumulative else 'weekly_reported',unit='persons',missing_status='not_reported' if value is None else 'reported')
def ingest(path, job_id=None):
    raw=Path(path).read_bytes();digest=hashlib.sha256(raw).hexdigest()
    with SessionLocal() as db:
        source=db.scalar(select(DataSource).where(DataSource.name==SOURCE_NAME))
        if not source:
            source=DataSource(name=SOURCE_NAME,url=URL,license='CC BY 4.0 with WHO additional terms: https://data.who.int/dashboards/covid19/data',metadata_json={'frequency':'weekly','time_basis':'date reported to WHO','definition':'weekly statistical release; retrospective revisions possible'})
            db.add(source);db.commit()
        job=db.get(SyncJob,job_id) if job_id else SyncJob(source_id=source.id,status='running',attempts=1,started_at=datetime.now(timezone.utc))
        if not job or job.source_id!=source.id:raise ValueError('Sync job source mismatch')
        if not job_id:db.add(job);db.commit()
        try:
            version=db.scalar(select(DatasetVersion).where(DatasetVersion.source_id==source.id,DatasetVersion.sha256==digest))
            if version:
                source.last_success_at=datetime.now(timezone.utc);job.error=None;job.status='succeeded';job.rows_written=0;job.finished_at=source.last_success_at;job.error=None;db.commit();return 0
            rows=list(parse(raw))
            if not rows:raise ValueError('WHO file has no valid observations')
            if not version:
                key='sources/'+digest+'.csv';target=safe_file(key);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
                version=DatasetVersion(source_id=source.id,sha256=digest,storage_key=key,retrieved_at=datetime.now(timezone.utc));db.add(version);db.flush()
            disease=db.scalar(select(Disease).where(Disease.name=='COVID-19'))
            if not disease:disease=Disease(name='COVID-19',name_en='COVID-19',disease_type='viral',transmission=['respiratory']);db.add(disease);db.flush()
            countries={r.iso2:r for r in db.scalars(select(Country))}
            existing={(r.geography_key,r.metric,r.period_end):r for r in db.scalars(select(Observation).where(Observation.source_id==source.id))}
            for data in rows:
                code=data.pop('code');name=data.pop('name')
                if code not in countries:
                    country=Country(iso2=code,name=name);db.add(country);db.flush();countries[code]=country
                row=existing.get((code,data['metric'],data['period_end']))
                if row:
                    if row.value!=data['value'] or row.missing_status!=data['missing_status']:
                        row.revision_history=[*row.revision_history,{'value':str(row.value) if row.value is not None else None,'missing_status':row.missing_status,'dataset_version_id':row.dataset_version_id,'revision':row.revision}];row.revision+=1
                        for k,v in data.items():setattr(row,k,v)
                        row.dataset_version_id=version.id
                else:db.add(Observation(**data,disease_id=disease.id,country_id=countries[code].id,geography_key=code,source_id=source.id,dataset_version_id=version.id))
            source.last_success_at=datetime.now(timezone.utc);job.error=None;job.status='succeeded';job.rows_written=len(rows);job.finished_at=datetime.now(timezone.utc);db.commit();return len(rows)
        except Exception as exc:
            db.rollback();job=db.get(SyncJob,job.id);job.status='failed';job.error=str(exc)[:2000];job.finished_at=datetime.now(timezone.utc);db.commit();raise
if __name__=='__main__':
    import sys
    print('observations processed:',ingest(sys.argv[1]))

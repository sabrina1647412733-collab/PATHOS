from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Column, String, Text, Date, DateTime, ForeignKey, JSON, Numeric, Integer, BigInteger, Boolean, UniqueConstraint, CheckConstraint, Index
from geoalchemy2 import Geometry
from .db import Base
def uid(): return str(uuid4())
class Entity:
    id = Column(String(36), primary_key=True, default=uid)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
class Disease(Entity, Base):
    __tablename__='diseases'
    name=Column(String(200),nullable=False,unique=True)
    name_en=Column(String(200))
    disease_type=Column(String(100))
    transmission=Column(JSON,nullable=False,default=list)
    description=Column(Text)
class DataSource(Entity, Base):
    __tablename__='data_sources'
    name=Column(String(200),nullable=False,unique=True)
    url=Column(Text,nullable=False)
    license=Column(Text,nullable=False)
    last_success_at=Column(DateTime(timezone=True))
    metadata_json=Column(JSON,default=dict,nullable=False)
class Pathogen(Entity, Base):
    __tablename__='pathogens'
    name=Column(String(200),nullable=False)
    disease_id=Column(ForeignKey('diseases.id'))
    classification=Column(Text)
    structure=Column(JSON)
    source_id=Column(ForeignKey('data_sources.id'),nullable=False)
class Country(Entity, Base):
    __tablename__='countries'
    name=Column(String(200),nullable=False)
    iso2=Column(String(2),unique=True,nullable=False)
    iso3=Column(String(3),unique=True)
    geometry=Column(Geometry('MULTIPOLYGON',srid=4326))
    geography_provenance=Column(JSON,nullable=False,default=dict)
class Region(Entity, Base):
    __tablename__='regions'
    name=Column(String(200),nullable=False)
    country_id=Column(ForeignKey('countries.id'),nullable=False,index=True)
    code=Column(String(100),unique=True,nullable=False)
    geometry=Column(Geometry('MULTIPOLYGON',srid=4326))
    geography_provenance=Column(JSON,nullable=False,default=dict)
class OutbreakEvent(Entity, Base):
    __tablename__='outbreak_events'
    title=Column(Text,nullable=False)
    external_id=Column(Text,nullable=False)
    disease_id=Column(ForeignKey('diseases.id'),index=True)
    country_id=Column(ForeignKey('countries.id'),index=True)
    region_id=Column(ForeignKey('regions.id'),index=True)
    reported_at=Column(DateTime(timezone=True),nullable=False,index=True)
    source_id=Column(ForeignKey('data_sources.id'),nullable=False)
    source_url=Column(Text,nullable=False)
    description=Column(Text)
    location=Column(Geometry('POINT',srid=4326))
    location_precision=Column(String(30),nullable=False,default='unknown')
    location_source=Column(Text)
    provenance=Column(JSON,nullable=False,default=dict)
    __table_args__=(UniqueConstraint('source_id','external_id'),CheckConstraint("location_precision IN ('unknown','country','region','city','exact')"),CheckConstraint("location IS NULL OR (location_source IS NOT NULL AND location_precision IN ('city','exact'))",name='no_false_precision'))
class DatasetVersion(Entity, Base):
    __tablename__='dataset_versions'
    source_id=Column(ForeignKey('data_sources.id'),nullable=False)
    sha256=Column(String(64),nullable=False)
    storage_key=Column(Text,nullable=False)
    retrieved_at=Column(DateTime(timezone=True),nullable=False)
    __table_args__=(UniqueConstraint('source_id','sha256'),)
class Observation(Entity, Base):
    __tablename__='epidemiological_observations'
    disease_id=Column(ForeignKey('diseases.id'),nullable=False,index=True)
    country_id=Column(ForeignKey('countries.id'),nullable=False,index=True)
    region_id=Column(ForeignKey('regions.id'),index=True)
    geography_key=Column(String(100),nullable=False)
    source_id=Column(ForeignKey('data_sources.id'),nullable=False,index=True)
    dataset_version_id=Column(ForeignKey('dataset_versions.id'),nullable=False)
    metric=Column(String(100),nullable=False)
    value=Column(Numeric)
    unit=Column(String(50),nullable=False)
    period_start=Column(Date,nullable=False,index=True)
    period_end=Column(Date,nullable=False)
    reported_at=Column(Date,nullable=False)
    frequency=Column(String(30),nullable=False)
    missing_status=Column(String(30),nullable=False,default='reported')
    revision=Column(Integer,nullable=False,default=1)
    revision_history=Column(JSON,nullable=False,default=list)
    __table_args__=(UniqueConstraint('disease_id','geography_key','source_id','metric','period_start','period_end'),CheckConstraint('period_end >= period_start'),CheckConstraint("(missing_status = 'reported' AND value IS NOT NULL) OR (missing_status <> 'reported' AND value IS NULL)"))
class SyncJob(Entity, Base):
    __tablename__='data_sync_jobs'
    source_id=Column(ForeignKey('data_sources.id'),nullable=False)
    status=Column(String(30),nullable=False)
    attempts=Column(Integer,nullable=False,default=0)
    started_at=Column(DateTime(timezone=True),nullable=False)
    finished_at=Column(DateTime(timezone=True))
    error=Column(Text)
    rows_written=Column(Integer,default=0,nullable=False)
class Organ(Entity, Base):
    __tablename__='human_organs'
    name=Column(String(200),nullable=False,unique=True)
    anatomy=Column(Text)
    source_id=Column(ForeignKey('data_sources.id'),nullable=False)
class Mechanism(Entity, Base):
    __tablename__='infection_mechanisms'
    disease_id=Column(ForeignKey('diseases.id'),nullable=False)
    organ_id=Column(ForeignKey('human_organs.id'),nullable=False)
    pathogen_id=Column(ForeignKey('pathogens.id'))
    tissue=Column(Text)
    cell=Column(Text)
    evidence=Column(Text,nullable=False)
    references=Column(JSON,nullable=False)
    image_sources=Column(JSON,nullable=False,default=list)
class Owned(Entity):
    owner_id=Column(String(100),nullable=False,index=True)
class Project(Owned, Base):
    __tablename__='research_projects'
    name=Column(String(200),nullable=False)
    notes=Column(Text)
class Image(Owned, Base):
    __tablename__='microscopy_images'
    storage_key=Column(Text,nullable=False,unique=True)
    sha256=Column(String(64),nullable=False)
    size_bytes=Column(BigInteger,nullable=False)
    mime_type=Column(String(100),nullable=False)
    width_px=Column(Integer,nullable=False)
    height_px=Column(Integer,nullable=False)
    pixel_size_um=Column(Numeric)
    source=Column(Text,nullable=False)
    license=Column(Text,nullable=False)
    project_id=Column(ForeignKey('research_projects.id'))
class Analysis(Owned, Base):
    __tablename__='image_analysis_jobs'
    image_id=Column(ForeignKey('microscopy_images.id'),nullable=False)
    algorithm=Column(String(200),nullable=False)
    algorithm_version=Column(String(100),nullable=False)
    parameters=Column(JSON,nullable=False)
    status=Column(String(30),nullable=False,default='queued')
    started_at=Column(DateTime(timezone=True))
    finished_at=Column(DateTime(timezone=True))
    error=Column(Text)
class Segmentation(Owned, Base):
    __tablename__='segmentation_results'
    job_id=Column(ForeignKey('image_analysis_jobs.id'),unique=True,nullable=False)
    mask_artifact_id=Column(ForeignKey('research_artifacts.id'),nullable=False)
    statistics=Column(JSON,nullable=False)
    area_unit=Column(String(10),nullable=False,default='px2')
    evaluation=Column(JSON)
    ground_truth_artifact_id=Column(ForeignKey('research_artifacts.id'))
    __table_args__=(CheckConstraint('evaluation IS NULL OR ground_truth_artifact_id IS NOT NULL'),)
class Forecast(Owned, Base):
    __tablename__='forecast_experiments'
    project_id=Column(ForeignKey('research_projects.id'))
    dataset_version_id=Column(ForeignKey('dataset_versions.id'),nullable=False)
    algorithm=Column(String(200),nullable=False)
    algorithm_version=Column(String(100),nullable=False)
    train_start=Column(Date,nullable=False)
    train_end=Column(Date,nullable=False)
    test_start=Column(Date,nullable=False)
    test_end=Column(Date,nullable=False)
    parameters=Column(JSON,nullable=False)
    metrics=Column(JSON)
    predictions=Column(JSON)
    status=Column(String(30),nullable=False,default='recorded')
    __table_args__=(CheckConstraint('train_start <= train_end AND train_end < test_start AND test_start <= test_end'),)
class Simulation(Owned, Base):
    __tablename__='simulation_experiments'
    project_id=Column(ForeignKey('research_projects.id'))
    model=Column(String(100),nullable=False)
    algorithm_version=Column(String(100),nullable=False)
    parameters=Column(JSON,nullable=False)
    result=Column(JSON)
    result_kind=Column(String(30),nullable=False,default='simulation')
class Artifact(Owned, Base):
    __tablename__='research_artifacts'
    project_id=Column(ForeignKey('research_projects.id'))
    storage_key=Column(Text,nullable=False,unique=True)
    sha256=Column(String(64),nullable=False)
    size_bytes=Column(BigInteger,nullable=False)
    mime_type=Column(String(100),nullable=False)
    kind=Column(String(50),nullable=False)
    provenance=Column(JSON,nullable=False)
class UserAccount(Entity, Base):
    __tablename__='user_accounts'
    username=Column(String(80),nullable=False,unique=True)
    display_name=Column(String(120),nullable=False)
    password_hash=Column(Text,nullable=False)
    role=Column(String(20),nullable=False,default='researcher')
    is_active=Column(Boolean,nullable=False,default=True)
    last_login_at=Column(DateTime(timezone=True))
class UserSession(Entity, Base):
    __tablename__='user_sessions'
    token_hash=Column(String(64),nullable=False,unique=True,index=True)
    user_id=Column(ForeignKey('user_accounts.id'),nullable=False,index=True)
    expires_at=Column(DateTime(timezone=True),nullable=False,index=True)
    last_seen_at=Column(DateTime(timezone=True),nullable=False)

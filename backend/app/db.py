import os
from pathlib import Path
# Local configuration is ignored by Git; deployment environment takes precedence.
config_path=Path(__file__).resolve().parents[2]/'.env'
if config_path.exists():
    for line in config_path.read_text().splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key,value=line.split('=',1)
            os.environ.setdefault(key.strip(),value.strip())
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
class Base(DeclarativeBase): pass
engine = create_engine(os.getenv("DATABASE_URL", "postgresql+psycopg://pathos:pathos@localhost:5432/pathos"), pool_pre_ping=True, connect_args={"connect_timeout": 5})
SessionLocal = sessionmaker(engine, expire_on_commit=False)
def session():
    with SessionLocal() as db:
        yield db

import os
import pytest
from sqlalchemy import text
from app.db import engine
pytestmark=pytest.mark.skipif(os.getenv('RUN_POSTGIS_TESTS')!='1',reason='Requires migrated PostgreSQL/PostGIS')
def test_real_postgis_and_persistence():
    with engine.begin() as c:
        assert c.scalar(text("SELECT ST_Intersects(ST_SetSRID(ST_Point(10,20),4326),ST_MakeEnvelope(0,0,30,30,4326))")) is True
        c.execute(text("INSERT INTO diseases(id,name,created_at,transmission) VALUES ('integration-persistence','Integration persistence test',now(),'[]') ON CONFLICT (id) DO NOTHING"))
    engine.dispose()
    with engine.connect() as c:
        assert c.scalar(text("SELECT name FROM diseases WHERE id='integration-persistence'"))=='Integration persistence test'
    with engine.begin() as c:c.execute(text("DELETE FROM diseases WHERE id='integration-persistence'"))

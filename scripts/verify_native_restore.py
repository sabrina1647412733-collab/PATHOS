"""Back up PATHOS and restore into an isolated, disposable native database.

Uses only this project's PostgreSQL binaries and E-drive runtime directories.
Never restores over the active database. Credentials stay in process memory.
"""
from pathlib import Path
import hashlib,json,os,subprocess,sys,tarfile,uuid
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.db import engine
from app.dependencies import STORE
import psycopg
from psycopg import sql

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def run():
    url=engine.url
    if url.host not in ('127.0.0.1','localhost') or url.database!='pathos':
        raise RuntimeError('This acceptance tool only targets the local PATHOS database')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    directory=ROOT/'.runtime/backups'/stamp;directory.mkdir(parents=True)
    restored=ROOT/'.runtime/restore-drill'/stamp;restored.mkdir(parents=True)
    dump=directory/'pathos.dump';files=directory/'files.tar.gz';bin_dir=ROOT/'.runtime/pgsql/bin'
    target='pathos_restore_'+uuid.uuid4().hex[:12]
    connection={'host':url.host,'port':url.port,'user':url.username,'password':url.password}
    environment={**os.environ,'PGPASSWORD':url.password or ''}
    common=['--host',url.host,'--port',str(url.port),'--username',url.username]
    def execute(program,arguments):
        completed=subprocess.run([str(bin_dir/(program+'.exe')),*common,*arguments],env=environment,capture_output=True,timeout=180)
        (directory/(program+'.log')).write_bytes(completed.stderr)
        if completed.returncode:raise RuntimeError(program+' failed; see its local log')
    report={'time_utc':stamp,'scope':'native PostgreSQL/PostGIS recovery; not Docker acceptance','temporary_database':target,'database':dump.name,'files':files.name}
    created=False
    try:
        with psycopg.connect(**connection,dbname=url.database) as source:
            source.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            snapshot=source.execute('SELECT pg_export_snapshot()').fetchone()[0]
            tables=[r[0] for r in source.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename<>'spatial_ref_sys' ORDER BY tablename")]
            expected={name:source.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(name))).fetchone()[0] for name in tables}
            tracked=[]
            for table in ('microscopy_images','research_artifacts'):
                tracked.extend(source.execute(sql.SQL('SELECT storage_key,sha256 FROM {}').format(sql.Identifier(table))).fetchall())
            execute('pg_dump',['--dbname',url.database,'--format=custom','--no-owner','--no-acl','--snapshot',snapshot,'--file',str(dump)])
            with tarfile.open(files,'w:gz') as archive:
                for file in sorted(STORE.rglob('*')):
                    if file.is_file() and '_cache' not in file.relative_to(STORE).parts:
                        if not file.resolve().is_relative_to(STORE):raise RuntimeError('Unsafe storage link')
                        archive.add(file,arcname=file.relative_to(STORE).as_posix(),recursive=False)
        print('Created consistent database snapshot and persistent-file archive',flush=True)
        with psycopg.connect(**connection,dbname='postgres',autocommit=True) as admin:
            if admin.execute('SELECT 1 FROM pg_database WHERE datname=%s',(target,)).fetchone():raise RuntimeError('Temporary database already exists')
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(target)));created=True
        execute('pg_restore',['--dbname',target,'--no-owner','--no-acl','--exit-on-error',str(dump)])
        with tarfile.open(files,'r:gz') as archive:archive.extractall(restored,filter='data')
        with psycopg.connect(**connection,dbname=target) as restored_db:
            actual={name:restored_db.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(name))).fetchone()[0] for name in tables}
            if actual!=expected:raise RuntimeError('Restored row counts do not match snapshot')
            postgis=restored_db.execute('SELECT postgis_lib_version()').fetchone()[0]
            spatial=restored_db.execute('SELECT count(*) FROM countries WHERE geometry IS NOT NULL AND ST_IsValid(geometry)').fetchone()[0]
            if not spatial:raise RuntimeError('Restored spatial geometries unavailable')
        for key,sha in tracked:
            path=(restored/key).resolve()
            if not path.is_relative_to(restored.resolve()) or not path.is_file() or digest(path)!=sha:
                raise RuntimeError('Restored research file integrity mismatch')
        report.update({'passed':True,'tables':actual,'postgis':postgis,'valid_country_geometries':spatial,'research_files_verified':len(tracked),'database_sha256':digest(dump),'files_sha256':digest(files),'restored_files_directory':str(restored)})
    finally:
        if created:
            with psycopg.connect(**connection,dbname='postgres',autocommit=True) as admin:
                if not target.startswith('pathos_restore_'):raise RuntimeError('Unexpected cleanup target')
                admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(target)))
            report['temporary_database_removed']=True
        (directory/'RESTORE_VERIFICATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'.runtime/backups/LATEST.json').write_text(json.dumps({**report,'backup_directory':str(directory)},ensure_ascii=False,indent=2),encoding='utf-8')
    public={k:v for k,v in report.items() if k not in ('temporary_database','restored_files_directory')}
    (ROOT/'docs/native-restore-validation.json').write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'passed':True,'tables':len(report['tables']),'postgis':postgis,'research_files_verified':len(tracked)}))

if __name__=='__main__':run()

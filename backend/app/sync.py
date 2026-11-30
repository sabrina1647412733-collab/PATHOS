"""Bounded official WHO downloads, durable jobs, snapshots and source-level locks."""
import argparse
import hashlib
import html
import json
import re
import time
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from uuid import UUID
from urllib.parse import quote
import httpx
from sqlalchemy import select, text
from .db import SessionLocal, engine
from . import models as m
from .dependencies import safe_file

DON_URL = 'https://www.who.int/api/news/diseaseoutbreaknews'
COVID_URL = 'https://srhdpeuwpubsa.blob.core.windows.net/whdh/COVID/WHO-COVID-19-global-data.csv'
SOURCES = {
    'who-don': ('WHO Disease Outbreak News', DON_URL, 82001),
    'who-covid': ('WHO COVID-19 weekly', COVID_URL, 82002),
}


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def plain(value):
    parser = PlainText(); parser.feed(value or '')
    return ' '.join(' '.join(parser.parts).split())


def normalize(value):
    return re.sub(r'[^a-z0-9]', '', html.unescape(value).casefold())


def parse_don(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('WHO DON returned no reports; refusing to replace existing data')
    result = {}
    now = datetime.now(timezone.utc)
    for row in rows:
        identifier = str(UUID(row['Id']))
        title = plain(row.get('OverrideTitle') if row.get('UseOverrideTitle') and row.get('OverrideTitle') else row['Title'])
        slug = row['UrlName']
        if not title or len(title) > 2000 or (not isinstance(slug,str) or not slug.strip() or len(slug)>500 or any(c in slug for c in '/\\?#') or any(ord(c)<32 for c in slug)):
            raise ValueError('Invalid WHO title or canonical URL slug')
        reported = datetime.fromisoformat((row.get('PublicationDateAndTime') or row['PublicationDate']).replace('Z', '+00:00'))
        modified = datetime.fromisoformat(row['LastModified'].replace('Z', '+00:00'))
        if reported.tzinfo is None or modified.tzinfo is None:
            raise ValueError('WHO publication timestamps require timezone')
        if reported > now:
            continue  # scheduled reports are not yet published observations
        item = {'external_id': identifier, 'title': title, 'reported_at': reported,
                'source_url': 'https://www.who.int/emergencies/disease-outbreak-news/item/' + quote(slug.strip(), safe='-_.()~'),
                'modified_at': modified.isoformat()}
        if identifier in result and result[identifier] != item:
            raise ValueError('Conflicting WHO report identifier within one snapshot')
        result[identifier] = item
    if not result:
        raise ValueError('No published WHO reports in response')
    return list(result.values())


def download_don(client, since, max_pages):
    pages = []; rows = []
    fields = 'Id,Title,OverrideTitle,UseOverrideTitle,UrlName,PublicationDate,PublicationDateAndTime,LastModified'
    for page in range(max_pages):
        response = client.get(DON_URL, params={'$top': 100, '$skip': page * 100,
            '$orderby': 'LastModified desc', '$select': fields,
            '$filter': 'PublicationDate ge ' + str(since) + 'T00:00:00Z'})
        response.raise_for_status()
        if len(response.content) > 5_000_000:
            raise ValueError('WHO DON response exceeds bounded page size')
        payload = response.json()
        records = payload.get('value')
        if not isinstance(records, list):
            raise ValueError('WHO DON schema changed')
        pages.append(payload); rows.extend(records)
        if len(records) < 100:
            break
    raw = json.dumps(pages, sort_keys=True, ensure_ascii=False).encode('utf-8')
    if len(raw) > 25_000_000:
        raise ValueError('WHO DON snapshot exceeds limit')
    return raw, parse_don(rows), len(pages)


def ingest_don(db, source, raw, reports, pages):
    digest = hashlib.sha256(raw).hexdigest(); key = 'sources/' + digest + '.json'
    path = safe_file(key); path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    version = db.scalar(select(m.DatasetVersion).where(m.DatasetVersion.source_id == source.id, m.DatasetVersion.sha256 == digest))
    if not version:
        version = m.DatasetVersion(source_id=source.id, sha256=digest, storage_key=key, retrieved_at=datetime.now(timezone.utc))
        db.add(version); db.flush()
    countries = {normalize(c.name): c for c in db.scalars(select(m.Country))}
    by_iso = {c.iso2: c for c in countries.values()}
    for alias, iso in {'Kingdom of Saudi Arabia': 'SA', 'Republic of the Congo': 'CG', 'Democratic Republic of the Congo': 'CD', 'Viet Nam': 'VN'}.items():
        if iso in by_iso:
            countries[normalize(alias)] = by_iso[iso]
    diseases = {d.name: d.id for d in db.scalars(select(m.Disease))}
    aliases = [('COVID-19', r'^covid-19\b'), ('登革热', r'^dengue\b'), ('麻疹', r'^measles\b'),
               ('埃博拉病毒病', r'^ebola (?:virus )?disease\b'), ('流感', r'^seasonal influenza\b')]
    written = 0
    for item in reports:
        split = re.split(r'\s+[–—-]\s+', item['title'])
        country = countries.get(normalize(split[-1])) if len(split) > 1 else None
        disease_id = next((diseases.get(name) for name, pattern in aliases if re.search(pattern, item['title'], re.I)), None)
        row = db.scalar(select(m.OutbreakEvent).where(m.OutbreakEvent.source_id == source.id, m.OutbreakEvent.external_id == item['external_id']))
        values = {k: item[k] for k in ['title', 'reported_at', 'source_url']}
        values.update(country_id=country.id if country else None, disease_id=disease_id,
            location_precision='country' if country else 'unknown', location=None,
            location_source=item['source_url'] if country else None,
            description='Official WHO Disease Outbreak News report. Read the linked original for scope and evidence; this is not a case-count observation.')
        changed = row is None or any(getattr(row, k) != v for k, v in values.items()) or row.provenance.get('source_modified_at') != item['modified_at']
        if not changed:
            continue
        history = list(row.provenance.get('revision_history', [])) if row else []
        if row:
            history.append({'title': row.title, 'source_url': row.source_url, 'reported_at': row.reported_at.isoformat(),
                'dataset_version_id': row.provenance.get('dataset_version_id'), 'source_modified_at': row.provenance.get('source_modified_at')})
        else:
            row = m.OutbreakEvent(source_id=source.id, external_id=item['external_id']); db.add(row)
        for k, v in values.items():
            setattr(row, k, v)
        row.provenance = {'dataset_version_id': version.id, 'source_modified_at': item['modified_at'],
            'location_method': 'Exact WHO title country suffix only; unresolved or multi-country reports remain unlocated',
            'disease_method': 'Curated exact disease-prefix patterns; other diagnoses remain unclassified', 'revision_history': history}
        written += 1
    source.metadata_json = {**source.metadata_json, 'adapter': 'who-don-odata-1', 'snapshot_sha256': digest,
        'reports_in_snapshot': len(reports), 'pages': pages, 'ordering': 'LastModified desc', 'coverage_complete': False, 'oldest_report_in_snapshot': min(i['reported_at'] for i in reports).isoformat(),
        'scope': 'Bounded published official reports; not exhaustive surveillance or case statistics',
        'license_verified': False, 'redistribution_note': 'Titles, provenance and source links; WHO content terms require review before redistribution'}
    return written


def run_source(name, *, since=date(2020, 1, 1), max_pages=3, transport=None, wait=time.sleep):
    if name not in SOURCES or not 1 <= max_pages <= 30:
        raise ValueError('Unsupported source or page limit')
    label, url, lock_id = SOURCES[name]
    with engine.connect() as lock:
        if not lock.scalar(text('SELECT pg_try_advisory_lock(:id)'), {'id': lock_id}):
            return {'source': name, 'status': 'busy'}
        try:
            with SessionLocal() as db:
                source = db.scalar(select(m.DataSource).where(m.DataSource.name == label))
                if not source:
                    source = m.DataSource(name=label, url=url, license='WHO source terms: https://www.who.int/about/policies/publishing/copyright', metadata_json={})
                    db.add(source); db.flush()
                source.url = url
                # Holding the source lock proves any old running job has no active worker.
                for stale in db.scalars(select(m.SyncJob).where(m.SyncJob.source_id == source.id, m.SyncJob.status == 'running')):
                    stale.status = 'failed'; stale.error = 'Previous sync worker interrupted'; stale.finished_at = datetime.now(timezone.utc)
                job = m.SyncJob(source_id=source.id, status='running', started_at=datetime.now(timezone.utc))
                db.add(job); db.commit(); job_id = job.id; source_id = source.id
            for attempt in range(1, 4):
                with SessionLocal() as db:
                    job = db.get(m.SyncJob, job_id); job.attempts = attempt; db.commit()
                try:
                    with httpx.Client(timeout=25, follow_redirects=True, transport=transport) as client:
                        if name == 'who-don':
                            raw, reports, pages = download_don(client, since, max_pages)
                            with SessionLocal() as db:
                                source = db.get(m.DataSource, source_id); job = db.get(m.SyncJob, job_id)
                                written = ingest_don(db, source, raw, reports, pages)
                                source.last_success_at = datetime.now(timezone.utc)
                                source.metadata_json = {**source.metadata_json, 'last_remote_success_at': source.last_success_at.isoformat()}
                                job.status = 'succeeded'; job.rows_written = written; job.finished_at = source.last_success_at; job.error = None
                                db.commit()
                        else:
                            response = client.get(COVID_URL); response.raise_for_status()
                            if len(response.content) > 30_000_000:
                                raise ValueError('WHO CSV exceeds 30 MB')
                            raw = response.content
                            path = safe_file('sources/download-' + hashlib.sha256(raw).hexdigest() + '.csv')
                            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
                            from .covid import ingest
                            written = ingest(path, job_id=job_id)
                            with SessionLocal() as db:
                                source = db.get(m.DataSource, source_id)
                                source.metadata_json = {**source.metadata_json, 'last_remote_success_at': datetime.now(timezone.utc).isoformat()}
                                db.commit()
                    return {'source': name, 'status': 'succeeded', 'job_id': job_id, 'rows_written': written}
                except Exception as exc:
                    with SessionLocal() as db:
                        job = db.get(m.SyncJob, job_id); job.status = 'running' if attempt < 3 else 'failed'
                        job.error = str(exc)[:2000]; job.finished_at = datetime.now(timezone.utc) if attempt == 3 else None; db.commit()
                    if attempt < 3:
                        wait(2 ** (attempt - 1))
            return {'source': name, 'status': 'failed', 'job_id': job_id}
        finally:
            lock.execute(text('SELECT pg_advisory_unlock(:id)'), {'id': lock_id}); lock.commit()


def run():
    return run_source('who-don')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('source', choices=SOURCES)
    parser.add_argument('--since', type=date.fromisoformat, default=date(2020, 1, 1))
    parser.add_argument('--max-pages', type=int, default=3); args = parser.parse_args()
    print(json.dumps(run_source(args.source, since=args.since, max_pages=args.max_pages)))

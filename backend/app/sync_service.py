"""Local/Compose periodic sync process; no OS-wide scheduled task is installed."""
import argparse
import json
import signal
import threading
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from .db import SessionLocal
from .models import DataSource, SyncJob
from .sync import SOURCES, run_source


def due(name, interval):
    with SessionLocal() as db:
        source = db.scalar(select(DataSource).where(DataSource.name == SOURCES[name][0]))
        if not source:
            return True
        job = db.scalar(select(SyncJob).where(SyncJob.source_id == source.id).order_by(SyncJob.started_at.desc()).limit(1))
        if job and job.status == 'running':
            return datetime.now(timezone.utc) - job.started_at > timedelta(minutes=30)
        remote = source.metadata_json.get('last_remote_success_at')
        try:
            last = datetime.fromisoformat(remote) if remote else None
        except ValueError:
            last = None
        # A failed refresh retries in five minutes without erasing the previous success.
        if job and job.status == 'failed':
            return (datetime.now(timezone.utc) - (job.finished_at or job.started_at)).total_seconds() >= 300
        return last is None or (datetime.now(timezone.utc) - last).total_seconds() >= interval


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--once', action='store_true')
    parser.add_argument('--interval', type=int, default=21600); args = parser.parse_args()
    if args.interval < 300:
        parser.error('Minimum interval is five minutes')
    stopped = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopped.set())
    while not stopped.is_set():
        for name in SOURCES:
            if stopped.is_set():
                break
            try:
                if args.once or due(name, args.interval):
                    print(json.dumps(run_source(name)), flush=True)
            except Exception as exc:
                print(json.dumps({'source': name, 'status': 'service_error', 'error': str(exc)[:500]}), flush=True)
        if args.once:
            break
        stopped.wait(30)


if __name__ == '__main__':
    main()

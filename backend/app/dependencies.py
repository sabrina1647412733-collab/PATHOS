"""Shared API dependencies; importing a worker never initializes the web app."""
import hashlib
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from fastapi import Depends, Header, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import SessionLocal, session
from . import models as m

DB = Annotated[Session, Depends(session)]
STORE = Path(os.getenv('STORAGE_ROOT', 'E:/AI-Platform/PATHOS/storage')).resolve()


def owner(authorization: Annotated[str | None, Header()] = None):
    token = os.getenv('PATHOS_API_TOKEN')
    if not authorization:
        if not token:
            with SessionLocal() as db:
                if not db.scalar(select(func.count()).select_from(m.UserAccount)):
                    raise HTTPException(503, 'PATHOS_API_TOKEN must be configured; private access disabled')
        raise HTTPException(401, 'Authentication required')
    supplied = authorization.removeprefix('Bearer ').strip()
    # Legacy single-user token remains supported for local scripts and existing data.
    if token and secrets.compare_digest(supplied, token):
        return 'local-researcher'
    # New username/password sessions are server-side bearer tokens.
    digest = hashlib.sha256(supplied.encode('utf-8')).hexdigest()
    with SessionLocal() as db:
        row = db.scalar(select(m.UserSession).where(m.UserSession.token_hash == digest))
        if not row or row.expires_at < datetime.now(timezone.utc):
            raise HTTPException(401, 'Authentication required')
        row.last_seen_at = datetime.now(timezone.utc)
        db.commit()
        return row.user_id


Owner = Annotated[str, Depends(owner)]


def out(row):
    return jsonable_encoder({c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in ('geometry', 'location', 'storage_key', 'owner_id')})


def safe_file(key):
    path = (STORE / key).resolve()
    if not path.is_relative_to(STORE):
        raise HTTPException(400, 'Invalid storage key')
    return path

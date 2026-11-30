"""Local username/password accounts and server-side bearer sessions."""
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, func
from .dependencies import DB, Owner
from . import models as m

router = APIRouter(prefix='/api/auth', tags=['auth'])
SESSION_HOURS = 12
PBKDF2_ITERATIONS = 180000


class LoginInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    username: str
    password: str


class BootstrapInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    username: str
    display_name: str | None = None
    password: str


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, PBKDF2_ITERATIONS)
    return f'pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}'


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, iterations, salt, expected = encoded.split('$', 3)
        if scheme != 'pbkdf2_sha256':
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), int(iterations))
        return secrets.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


def issue_session(db, user: m.UserAccount) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    db.add(m.UserSession(
        token_hash=hashlib.sha256(token.encode('utf-8')).hexdigest(),
        user_id=user.id,
        expires_at=expires,
        last_seen_at=datetime.now(timezone.utc),
    ))
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return token, expires


def public_user(user: m.UserAccount) -> dict:
    return {'id': user.id, 'username': user.username, 'display_name': user.display_name, 'role': user.role}


@router.get('/status')
def status(db: DB):
    count = db.scalar(select(func.count()).select_from(m.UserAccount).where(m.UserAccount.is_active.is_(True)))
    return {'needs_bootstrap': not bool(count), 'session_hours': SESSION_HOURS}


@router.post('/bootstrap')
def bootstrap(body: BootstrapInput, db: DB):
    if db.scalar(select(func.count()).select_from(m.UserAccount)):
        raise HTTPException(409, '系统已经有账号，请直接登录')
    username, password = body.username.strip(), body.password
    if len(username) < 2 or len(password) < 8:
        raise HTTPException(422, '账号至少 2 个字符，密码至少 8 个字符')
    user = m.UserAccount(
        id='local-researcher',
        username=username,
        display_name=(body.display_name or username).strip() or username,
        password_hash=hash_password(password),
        role='admin',
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token, expires = issue_session(db, user)
    return {'token': token, 'expires_at': expires, 'user': public_user(user)}


@router.post('/login')
def login(body: LoginInput, db: DB):
    user = db.scalar(select(m.UserAccount).where(m.UserAccount.username == body.username.strip(), m.UserAccount.is_active.is_(True)))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, '账号或密码不正确')
    token, expires = issue_session(db, user)
    return {'token': token, 'expires_at': expires, 'user': public_user(user)}


@router.get('/me')
def me(db: DB, who: Owner):
    user = db.get(m.UserAccount, who)
    if not user:
        return {'id': 'local-researcher', 'username': 'local-researcher', 'display_name': '系统研究者', 'role': 'admin', 'legacy': True}
    return {**public_user(user), 'legacy': False}


@router.post('/logout')
def logout(db: DB, who: Owner):
    for session in db.scalars(select(m.UserSession).where(m.UserSession.user_id == who)):
        db.delete(session)
    db.commit()
    return {'ok': True}


class UserCreateInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    username: str
    display_name: str | None = None
    password: str
    role: str = 'researcher'


@router.post('/users')
def create_user(body: UserCreateInput, db: DB, who: Owner):
    current = db.get(m.UserAccount, who)
    if not current or current.role != 'admin':
        raise HTTPException(403, '仅管理员可创建账号')
    username = body.username.strip()
    if len(username) < 2 or len(body.password) < 8:
        raise HTTPException(422, '账号至少 2 个字符，密码至少 8 个字符')
    if db.scalar(select(m.UserAccount).where(m.UserAccount.username == username)):
        raise HTTPException(409, '账号已存在')
    user = m.UserAccount(username=username, display_name=(body.display_name or username).strip() or username,
                         password_hash=hash_password(body.password), role=body.role if body.role in ('admin', 'researcher') else 'researcher', is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    return public_user(user)

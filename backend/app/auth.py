import hashlib
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, Request, Response
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuthSession, User

COOKIE_NAME = "intake_session"
SESSION_HOURS = 8
password_hash = PasswordHash.recommended()


@dataclass
class AuthContext:
    user: User
    session: AuthSession


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User, response: Response) -> AuthSession:
    token = secrets.token_urlsafe(48)
    record = AuthSession(
        user_id=user.id,
        token_hash=hash_token(token),
        csrf_token=secrets.token_urlsafe(32),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        secure=os.getenv("COOKIE_SECURE", "true").lower() == "true",
        samesite="lax",
        max_age=SESSION_HOURS * 3600,
        path="/",
    )
    return record


def get_context(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required")
    record = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if record is None:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    expiry = record.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Session invalid")
    return AuthContext(user=user, session=record)


def require_csrf(
    context: AuthContext = Depends(get_context),
    x_csrf_token: str | None = Header(default=None),
) -> AuthContext:
    if not x_csrf_token or not secrets.compare_digest(x_csrf_token, context.session.csrf_token):
        raise HTTPException(status_code=403, detail="CSRF token missing or invalid")
    return context


def require_client(context: AuthContext = Depends(get_context)) -> AuthContext:
    if context.user.role != "client":
        raise HTTPException(status_code=403, detail="Client role required")
    return context


def require_reviewer(context: AuthContext = Depends(get_context)) -> AuthContext:
    if context.user.role != "reviewer":
        raise HTTPException(status_code=403, detail="Reviewer role required")
    return context


def require_client_write(context: AuthContext = Depends(require_csrf)) -> AuthContext:
    if context.user.role != "client":
        raise HTTPException(status_code=403, detail="Client role required")
    return context


def require_reviewer_write(context: AuthContext = Depends(require_csrf)) -> AuthContext:
    if context.user.role != "reviewer":
        raise HTTPException(status_code=403, detail="Reviewer role required")
    return context

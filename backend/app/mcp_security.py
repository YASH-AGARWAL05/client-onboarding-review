"""Short-lived, server-signed delegation bound to an active login and one application."""

import base64
import binascii
import hashlib
import hmac
import json
import os
import time

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth import AuthContext
from app.models import AuthSession, User
from app.workflow import scoped_application


def _secret() -> bytes:
    value = os.getenv("MCP_SHARED_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("MCP_SHARED_SECRET must have at least 32 characters")
    return value.encode()


def delegate(context: AuthContext, application_id: str) -> str:
    payload = {"session": context.session.id, "application": application_id, "exp": int(time.time()) + 120}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).rstrip(b"=")
    signature = hmac.new(_secret(), raw, hashlib.sha256).hexdigest()
    return raw.decode() + "." + signature


def verify(token: str) -> dict:
    try:
        raw, signature = token.split(".", 1)
        expected = hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        payload = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        if not isinstance(payload.get("session"), str) or not isinstance(payload.get("application"), str) or not isinstance(payload.get("exp"), int) or payload["exp"] < time.time():
            raise ValueError("scope or expiry")
        return payload
    except (ValueError, TypeError, UnicodeError, binascii.Error) as exc:
        raise HTTPException(status_code=401, detail="Invalid MCP delegation") from exc


def actor_for(db: Session, token: str, application_id: str) -> User:
    payload = verify(token)
    if payload["application"] != application_id:
        raise HTTPException(status_code=403, detail="MCP application scope mismatch")
    session = db.get(AuthSession, payload["session"])
    if session is None or session.expires_at.timestamp() <= time.time():
        raise HTTPException(status_code=401, detail="MCP login expired")
    actor = db.get(User, session.user_id)
    if actor is None:
        raise HTTPException(status_code=401, detail="MCP login invalid")
    scoped_application(db, application_id, actor)
    return actor

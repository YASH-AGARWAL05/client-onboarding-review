"""Persisted, user-scoped notices created in the same transaction as work."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Application, Notification, User


def notify_user(db: Session, user_id: str, application: Application, event_type: str, title: str, body: str) -> None:
    db.add(Notification(user_id=user_id, application_id=application.id, event_type=event_type,
                        title=title[:160], body=body[:300]))


def notify_reviewers(db: Session, application: Application, event_type: str, title: str, body: str, *, exclude_id: str | None = None) -> None:
    reviewers = db.scalars(select(User).where(User.workspace_id == application.workspace_id, User.role == "reviewer")).all()
    for reviewer in reviewers:
        if reviewer.id != exclude_id:
            notify_user(db, reviewer.id, application, event_type, title, body)

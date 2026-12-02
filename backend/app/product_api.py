"""Workspace counts, comments, notifications, activity and policy library."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import AuthContext, get_context, require_csrf
from app.db import get_db
from app.models import (
    Application,
    AuditEvent,
    ChunkEmbedding,
    Comment,
    DocumentVersion,
    EvidenceChunk,
    Notification,
    PolicyDocument,
    User,
    ValidationFlag,
    now_utc,
)
from app.notifications import notify_reviewers, notify_user
from app.workflow import scoped_application

router = APIRouter()


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


def _application_ids(db: Session, actor: User):
    query = select(Application.id).where(Application.workspace_id == actor.workspace_id)
    if actor.role == "client":
        query = query.where(Application.client_id == actor.id)
    return query


@router.get("/dashboard/summary")
def dashboard_summary(context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> dict:
    ids = _application_ids(db, context.user)
    statuses = {status: count for status, count in db.execute(select(Application.status, func.count()).where(Application.id.in_(ids)).group_by(Application.status))}
    open_findings = db.scalar(select(func.count()).select_from(ValidationFlag).where(ValidationFlag.application_id.in_(ids), ValidationFlag.active.is_(True), ValidationFlag.status == "open")) or 0
    processing = db.scalar(select(func.count()).select_from(DocumentVersion).where(DocumentVersion.application_id.in_(ids), DocumentVersion.status.in_(["queued", "processing"]))) or 0
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == context.user.id, Notification.read_at.is_(None))) or 0
    return {"total": sum(statuses.values()), "by_status": {name: statuses.get(name, 0) for name in ("draft", "submitted", "in_review", "changes_requested", "approved")},
            "open_findings": open_findings, "processing_documents": processing, "unread_notifications": unread}


@router.get("/applications/{application_id}/comments")
def list_comments(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    scoped_application(db, application_id, context.user)
    rows = db.execute(select(Comment, User.display_name, User.role).join(User, User.id == Comment.actor_id).where(Comment.application_id == application_id).order_by(Comment.created_at.asc(), Comment.id.asc())).all()
    return [{"id": comment.id, "actor_name": name, "actor_role": role, "body": comment.body, "created_at": comment.created_at.isoformat()} for comment, name, role in rows]


@router.post("/applications/{application_id}/comments", status_code=201)
def add_comment(application_id: str, data: CommentIn, context: AuthContext = Depends(require_csrf), db: Session = Depends(get_db)) -> dict:
    application = scoped_application(db, application_id, context.user, lock=True)
    if application.status == "approved":
        raise HTTPException(status_code=409, detail="Approved applications are read-only")
    body = data.body.strip()
    if not body:
        raise HTTPException(status_code=422, detail="Enter a comment")
    comment = Comment(application_id=application_id, actor_id=context.user.id, body=body)
    db.add(comment); db.flush()
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application_id, actor_id=context.user.id, event_type="comment.posted", detail=body[:300]))
    if context.user.role == "client":
        notify_reviewers(db, application, "comment.posted", "New client comment", f"{context.user.display_name} commented on {application.company_name}.")
    else:
        notify_user(db, application.client_id, application, "comment.posted", "New reviewer comment", f"{context.user.display_name} commented on {application.company_name}.")
    db.commit()
    return {"id": comment.id, "actor_name": context.user.display_name, "actor_role": context.user.role, "body": comment.body, "created_at": comment.created_at.isoformat()}


@router.get("/applications/{application_id}/activity")
def activity(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    scoped_application(db, application_id, context.user)
    rows = db.execute(select(AuditEvent, User.display_name).outerjoin(User, User.id == AuditEvent.actor_id).where(AuditEvent.application_id == application_id).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())).all()
    return [{"id": event.id, "event_type": event.event_type, "detail": event.detail,
             "actor_name": name or "System", "created_at": event.created_at.isoformat()} for event, name in rows]


@router.get("/notifications")
def notifications(unread_only: bool = False, limit: int = Query(default=50, ge=1, le=100), context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    query = select(Notification).where(Notification.user_id == context.user.id)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    rows = db.scalars(query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)).all()
    return [{"id": row.id, "application_id": row.application_id, "event_type": row.event_type, "title": row.title,
             "body": row.body, "read_at": row.read_at.isoformat() if row.read_at else None, "created_at": row.created_at.isoformat()} for row in rows]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, context: AuthContext = Depends(require_csrf), db: Session = Depends(get_db)) -> dict:
    row = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == context.user.id).with_for_update())
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if row.read_at is None:
        row.read_at = now_utc(); db.commit()
    return {"id": row.id, "read_at": row.read_at.isoformat()}


@router.post("/notifications/read-all")
def mark_all_read(context: AuthContext = Depends(require_csrf), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Notification).where(Notification.user_id == context.user.id, Notification.read_at.is_(None))).all()
    current = now_utc()
    for row in rows:
        row.read_at = current
    db.commit()
    return {"updated": len(rows)}


@router.get("/policies/library")
def policy_library(context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    policies = db.scalars(select(PolicyDocument).where(PolicyDocument.current.is_(True)).order_by(PolicyDocument.title)).all()
    result = []
    for policy in policies:
        chunk_count = db.scalar(select(func.count()).select_from(EvidenceChunk).where(EvidenceChunk.policy_id == policy.id)) or 0
        vector_count = db.scalar(select(func.count()).select_from(ChunkEmbedding).join(EvidenceChunk, EvidenceChunk.id == ChunkEmbedding.chunk_id).where(EvidenceChunk.policy_id == policy.id)) or 0
        result.append({"slug": policy.slug, "title": policy.title, "version": policy.version, "content": policy.content,
                       "created_at": policy.created_at.isoformat(), "passage_count": chunk_count, "vector_count": vector_count,
                       "index_status": "indexed" if chunk_count else "not_indexed"})
    return result

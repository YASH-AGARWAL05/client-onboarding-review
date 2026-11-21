import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Application, AuditEvent, Decision, User, now_utc
from app.schemas import ApplicationFields, ValidationOut

REQUIRED_DOCUMENTS = ("company_details", "invoice")
ALLOWED_TRANSITIONS = {
    "draft": {"submit": "submitted"},
    "submitted": {"begin_review": "in_review"},
    "in_review": {"request_changes": "changes_requested", "approve": "approved"},
    "changes_requested": {"resubmit": "submitted"},
    "approved": {},
}
FIELD_LABELS = {
    "company_name": "Company name",
    "registration_number": "Company registration number",
    "contact_name": "Contact name",
    "contact_email": "Contact email",
    "requested_service": "Requested service",
    "service_description": "Service description",
}


def scoped_application(db: Session, application_id: str, actor: User, *, lock: bool = False) -> Application:
    query = select(Application).where(
        Application.id == application_id,
        Application.workspace_id == actor.workspace_id,
    )
    if actor.role == "client":
        query = query.where(Application.client_id == actor.id)
    if lock:
        query = query.with_for_update()
    application = db.scalar(query)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


def check_version(application: Application, expected_version: int) -> None:
    if application.version != expected_version:
        raise HTTPException(status_code=409, detail="Application changed. Refresh and try again")


def validate_application(application: Application) -> ValidationOut:
    blockers: list[str] = []
    for field, label in FIELD_LABELS.items():
        if not getattr(application, field).strip():
            blockers.append(f"{label} is required")
    if application.contact_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", application.contact_email.strip()):
        blockers.append("Contact email is invalid")
    # Phase 3 introduces actual document records and processing checks. Until then,
    # no document can be treated as present or verified.
    blockers.extend(["Company details document is required", "Invoice document is required"])
    return ValidationOut(can_submit=not blockers, can_approve=False, blockers=blockers)


def update_fields(db: Session, application: Application, data: ApplicationFields, actor: User) -> Application:
    if actor.role != "client" or application.client_id != actor.id:
        raise HTTPException(status_code=403, detail="Client owner required")
    if application.status not in {"draft", "changes_requested"}:
        raise HTTPException(status_code=409, detail="Application is read-only in this state")
    for key, value in data.model_dump(exclude={"expected_version"}).items():
        setattr(application, key, value.strip())
    application.version += 1
    application.updated_at = now_utc()
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=actor.id, event_type="application.updated"))
    db.commit()
    db.refresh(application)
    return application


def transition(db: Session, application: Application, actor: User, action: str, reason: str | None = None) -> Application:
    to_status = ALLOWED_TRANSITIONS.get(application.status, {}).get(action)
    if to_status is None:
        raise HTTPException(status_code=409, detail="Action is not allowed in this state")
    if action in {"submit", "resubmit"}:
        if actor.role != "client" or application.client_id != actor.id:
            raise HTTPException(status_code=403, detail="Client owner required")
        blockers = validate_application(application).blockers
        if blockers:
            raise HTTPException(status_code=422, detail={"message": "Submission is blocked", "blockers": blockers})
    else:
        if actor.role != "reviewer" or actor.workspace_id != application.workspace_id:
            raise HTTPException(status_code=403, detail="Reviewer role required")
    if action == "request_changes" and not (reason or "").strip():
        raise HTTPException(status_code=422, detail="A reason is required")
    if action == "approve":
        blockers = validate_application(application).blockers
        if blockers:
            raise HTTPException(status_code=422, detail={"message": "Approval is blocked", "blockers": blockers})
    before = application.status
    application.status = to_status
    application.version += 1
    application.updated_at = now_utc()
    db.add(Decision(application_id=application.id, actor_id=actor.id, action=action, from_status=before, to_status=to_status, reason=reason.strip() if reason else None))
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=actor.id, event_type=f"application.{action}"))
    db.commit()
    db.refresh(application)
    return application

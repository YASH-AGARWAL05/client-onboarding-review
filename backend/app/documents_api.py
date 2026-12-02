"""Scoped document and review evidence endpoints."""

import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import (
    AuthContext,
    get_context,
    require_client_write,
    require_reviewer_write,
)
from app.db import get_db
from app.document_processing import MAX_FILE_BYTES
from app.document_rules import latest_documents, rebuild_discrepancy_flags
from app.models import (
    AuditEvent,
    DocumentVersion,
    ExtractedField,
    ReviewerCorrection,
    ValidationFlag,
    now_utc,
)
from app.queue import enqueue_document
from app.schemas import CorrectionIn, FlagResolutionIn
from app.storage import Storage, get_storage
from app.workflow import check_version, scoped_application

router = APIRouter()


def document_out(db: Session, document: DocumentVersion, latest: dict[str, DocumentVersion]) -> dict:
    fields = db.scalars(select(ExtractedField).where(ExtractedField.document_id == document.id).order_by(ExtractedField.field_name)).all()
    return {
        "id": document.id, "application_id": document.application_id,
        "document_type": document.document_type, "version": document.version,
        "is_current": latest[document.document_type].id == document.id,
        "original_filename": document.original_filename, "size_bytes": document.size_bytes,
        "media_type": document.media_type, "status": document.status,
        "error_message": document.error_message, "processing_attempts": document.processing_attempts,
        "created_at": document.created_at.isoformat(), "processed_at": document.processed_at.isoformat() if document.processed_at else None,
        "fields": [{"field_name": field.field_name, "value": field.value, "source_excerpt": field.source_excerpt, "page_number": field.page_number, "extraction_mode": field.extraction_mode} for field in fields],
    }


def scoped_document(db: Session, document_id: str, context: AuthContext) -> DocumentVersion:
    document = db.get(DocumentVersion, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    scoped_application(db, document.application_id, context.user)
    return document


@router.get("/applications/{application_id}/documents")
def list_documents(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    scoped_application(db, application_id, context.user)
    latest = latest_documents(db, application_id)
    documents = db.scalars(select(DocumentVersion).where(DocumentVersion.application_id == application_id).order_by(DocumentVersion.document_type, DocumentVersion.version.desc())).all()
    return [document_out(db, document, latest) for document in documents]


@router.post("/applications/{application_id}/documents", status_code=201)
async def upload_document(
    application_id: str, document_type: str = Form(), expected_version: int = Form(),
    file: UploadFile = File(), context: AuthContext = Depends(require_client_write),
    db: Session = Depends(get_db), storage: Storage = Depends(get_storage),
) -> dict:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, expected_version)
    if application.status not in {"draft", "changes_requested"}:
        raise HTTPException(status_code=409, detail="Documents cannot be changed in this state")
    if document_type not in {"company_details", "invoice"}:
        raise HTTPException(status_code=422, detail="Choose company details or invoice")
    filename = Path(file.filename or "").name[:255]
    suffix = Path(filename).suffix.lower()
    if not filename or suffix not in {".pdf", ".txt"}:
        raise HTTPException(status_code=422, detail="Choose a PDF or UTF-8 text file")
    content = await file.read(MAX_FILE_BYTES + 1)
    if not content or len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=422, detail="File must be between 1 byte and 8 MB")
    if suffix == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="The selected file is not a PDF")
    if suffix == ".txt":
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=422, detail="Plain text must use UTF-8") from exc
    latest = latest_documents(db, application.id)
    version = latest[document_type].version + 1 if document_type in latest else 1
    key = storage.save(content, suffix)
    document = DocumentVersion(
        application_id=application.id, document_type=document_type, version=version,
        original_filename=filename, storage_key=key,
        media_type="application/pdf" if suffix == ".pdf" else "text/plain",
        size_bytes=len(content), content_sha256=hashlib.sha256(content).hexdigest(), status="queued",
    )
    try:
        db.add(document)
        application.version += 1
        application.updated_at = now_utc()
        db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=context.user.id, event_type="document.uploaded", detail=f"{document_type} v{version}"))
        db.flush()
        rebuild_discrepancy_flags(db, application)
        db.commit()
    except (RedisError, OSError):
        db.rollback()
        storage.delete(key)
        raise
    try:
        enqueue_document(document.id)
    except (RedisError, OSError):
        document.status = "failed"
        document.error_message = "Processing could not be queued. Ask a reviewer to retry."
        db.commit()
    return document_out(db, document, latest_documents(db, application.id))


@router.get("/documents/{document_id}/download")
def download_document(document_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db), storage: Storage = Depends(get_storage)) -> FileResponse:
    document = scoped_document(db, document_id, context)
    path = storage.path(document.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found")
    return FileResponse(path, media_type=document.media_type, filename=document.original_filename, content_disposition_type="attachment")


@router.post("/documents/{document_id}/retry")
def retry_document(document_id: str, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> dict:
    document = scoped_document(db, document_id, context)
    if document.status != "failed":
        raise HTTPException(status_code=409, detail="Only failed documents can be retried")
    document.status = "queued"
    document.error_message = None
    db.commit()
    try:
        enqueue_document(document.id)
    except (RedisError, OSError):
        document.status = "failed"
        document.error_message = "Processing could not be queued. Try again later."
        db.commit()
        raise HTTPException(status_code=503, detail="Processing queue is unavailable") from None
    return document_out(db, document, latest_documents(db, document.application_id))


@router.get("/applications/{application_id}/flags")
def list_flags(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    scoped_application(db, application_id, context.user)
    flags = db.scalars(select(ValidationFlag).where(ValidationFlag.application_id == application_id).order_by(ValidationFlag.created_at.desc(), ValidationFlag.id)).all()
    return [{"id": flag.id, "code": flag.code, "message": flag.message, "status": flag.status, "active": flag.active, "source_document_id": flag.source_document_id, "comparison_document_id": flag.comparison_document_id, "resolution_reason": flag.resolution_reason, "created_at": flag.created_at.isoformat()} for flag in flags]


@router.post("/applications/{application_id}/flags/{flag_id}/resolve")
def resolve_flag(application_id: str, flag_id: str, data: FlagResolutionIn, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> dict:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    flag = db.scalar(select(ValidationFlag).where(ValidationFlag.id == flag_id, ValidationFlag.application_id == application_id))
    if flag is None:
        raise HTTPException(status_code=404, detail="Finding not found")
    if not flag.active or flag.status != "open":
        raise HTTPException(status_code=409, detail="Finding is no longer open")
    if data.status not in {"resolved", "dismissed"} or not data.reason.strip():
        raise HTTPException(status_code=422, detail="Resolution and reason are required")
    flag.status = data.status
    flag.resolution_reason = data.reason.strip()
    flag.resolved_by = context.user.id
    flag.resolved_at = now_utc()
    application.version += 1
    application.updated_at = now_utc()
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=context.user.id, event_type="flag.resolved", detail=f"{flag.code}: {data.status}"))
    db.commit()
    return {"id": flag.id, "status": flag.status, "active": flag.active}


@router.get("/applications/{application_id}/corrections")
def list_corrections(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    scoped_application(db, application_id, context.user)
    rows = db.scalars(select(ReviewerCorrection).where(ReviewerCorrection.application_id == application_id).order_by(ReviewerCorrection.created_at.desc())).all()
    return [{"id": row.id, "document_id": row.document_id, "field_name": row.field_name, "corrected_value": row.corrected_value, "reason": row.reason, "actor_id": row.actor_id, "created_at": row.created_at.isoformat()} for row in rows]


@router.post("/applications/{application_id}/corrections", status_code=201)
def add_correction(application_id: str, data: CorrectionIn, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> dict:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    if application.status != "in_review":
        raise HTTPException(status_code=409, detail="Corrections require an active review")
    document = db.get(DocumentVersion, data.document_id)
    if document is None or document.application_id != application.id:
        raise HTTPException(status_code=404, detail="Document not found")
    if data.field_name not in {"company_name", "registration_number", "invoice_number", "invoice_date"} or not data.corrected_value.strip() or not data.reason.strip():
        raise HTTPException(status_code=422, detail="A supported field, value and reason are required")
    correction = ReviewerCorrection(application_id=application.id, document_id=document.id, field_name=data.field_name, corrected_value=data.corrected_value.strip(), reason=data.reason.strip(), actor_id=context.user.id)
    db.add(correction)
    application.version += 1
    application.updated_at = now_utc()
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=context.user.id, event_type="reviewer.correction", detail=data.field_name))
    db.commit()
    return {"id": correction.id, "document_id": document.id, "field_name": correction.field_name, "corrected_value": correction.corrected_value, "reason": correction.reason}

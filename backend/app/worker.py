"""Idempotent processing of one immutable document version."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.document_processing import (
    UnreadableDocument,
    extract_labelled_fields,
    parse_document,
)
from app.document_rules import rebuild_discrepancy_flags
from app.indexing import index_document_resilient, remove_document_chunks
from app.models import Application, AuditEvent, DocumentVersion, ExtractedField, now_utc
from app.notifications import notify_user
from app.providers import embedding_provider
from app.storage import LocalStorage


def process_document(document_id: str, *, db: Session | None = None, storage: LocalStorage | None = None) -> None:
    owns_session = db is None
    db = db or Session(get_engine())
    storage = storage or LocalStorage()
    try:
        document = db.scalar(select(DocumentVersion).where(DocumentVersion.id == document_id).with_for_update())
        if document is None or document.status == "completed":
            return
        document.status = "processing"
        document.processing_attempts += 1
        document.processing_started_at = now_utc()
        document.error_message = None
        db.commit()
        try:
            pages = parse_document(storage.read(document.storage_key), "." + document.storage_key.rsplit(".", 1)[-1])
            values = extract_labelled_fields(pages)
        except (UnreadableDocument, OSError) as exc:
            document.status = "failed"
            document.error_message = str(exc) if isinstance(exc, UnreadableDocument) else "Stored file could not be read"
            document.processed_at = now_utc()
            document.extracted_text = None
            db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
            remove_document_chunks(db, document.id)
        else:
            db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
            document.extracted_text = "\n\n".join(text for _, text in pages)[:100000]
            for value in values:
                db.add(ExtractedField(document_id=document.id, field_name=value.field_name, value=value.value, extraction_mode="labelled_text", source_excerpt=value.source_excerpt, page_number=value.page_number))
            index_document_resilient(db, document, pages, embedding_provider())
            document.status = "completed"
            document.processed_at = now_utc()
        db.flush()
        application = db.get(Application, document.application_id)
        rebuild_discrepancy_flags(db, application)
        event = "document.completed" if document.status == "completed" else "document.failed"
        db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=None,
                          event_type=event, detail=f"{document.document_type} v{document.version}"))
        if document.status == "failed":
            notify_user(db, application.client_id, application, event, "Document needs attention", f"{document.document_type.replace('_', ' ').capitalize()} could not be processed.")
        db.commit()
    finally:
        if owns_session:
            db.close()

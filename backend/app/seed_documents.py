"""Explicit, repeatable fictional documents and preserved versions."""

import hashlib
import io
import json
import os
from pathlib import Path

from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import Application, AuditEvent, DocumentVersion
from app.queue import enqueue_document
from app.storage import LocalStorage


def content_bytes(filename: str, content: str) -> bytes:
    if filename.endswith(".txt"):
        return content.encode("utf-8")
    stream = io.BytesIO()
    pdf = canvas.Canvas(stream)
    text = pdf.beginText(60, 760)
    for line in content.splitlines():
        text.textLine(line)
    pdf.drawText(text)
    pdf.save()
    return stream.getvalue()


def seed_documents(db: Session, storage: LocalStorage) -> list[str]:
    source = Path(__file__).resolve().parents[1] / "data" / "demo_documents.json"
    created: list[str] = []
    for item in json.loads(source.read_text()):
        version = item.get("version", 1)
        existing = db.scalar(select(DocumentVersion).where(DocumentVersion.application_id == item["application_id"], DocumentVersion.document_type == item["document_type"], DocumentVersion.version == version))
        application = db.get(Application, item["application_id"])
        if application is None:
            continue
        detail = f"{item['document_type']} v{version}"
        seeded_event = db.scalar(select(AuditEvent).where(AuditEvent.application_id == application.id, AuditEvent.event_type == "document.seeded", AuditEvent.detail == detail))
        if seeded_event is None and existing is not None:
            db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=application.client_id, event_type="document.seeded", detail=detail))
        if existing is not None:
            continue
        suffix = Path(item["filename"]).suffix
        content = content_bytes(item["filename"], item["content"])
        key = storage.save(content, suffix)
        document = DocumentVersion(
            application_id=item["application_id"], document_type=item["document_type"], version=version,
            original_filename=item["filename"], storage_key=key,
            media_type="application/pdf" if suffix == ".pdf" else "text/plain",
            size_bytes=len(content), content_sha256=hashlib.sha256(content).hexdigest(), status="queued",
        )
        db.add(document)
        db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=application.client_id, event_type="document.seeded", detail=detail))
        db.flush()
        created.append(document.id)
    db.commit()
    return created


if __name__ == "__main__":
    if os.getenv("DEMO_MODE") != "1":
        raise SystemExit("Set DEMO_MODE=1 to seed fictional local demo data")
    with Session(get_engine()) as session:
        ids = seed_documents(session, LocalStorage())
    for document_id in ids:
        enqueue_document(document_id)
    print(f"Queued {len(ids)} fictional demo documents")

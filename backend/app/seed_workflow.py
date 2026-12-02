"""Advance new fictional scenarios using the same real workflow rules as users."""

import json
import os
import time
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.document_rules import latest_documents
from app.models import Application, DocumentVersion, User
from app.workflow import transition


def seed_workflow(db: Session) -> tuple[int, list[str]]:
    source = Path(__file__).resolve().parents[1] / "data" / "demo_applications.json"
    rows = json.loads(source.read_text())
    reviewer = db.scalar(select(User).where(User.email == "reviewer@intake.example.test"))
    if reviewer is None:
        raise ValueError("Seed the fictional reviewer first")
    document_source = json.loads((source.parent / "demo_documents.json").read_text())
    advanced = 0
    pending = []
    for item in rows[3:]:
        application = db.get(Application, item["id"])
        if application is None:
            pending.append(f"{item['id']}: application missing")
            continue
        target = item["status"]
        if application.status == target:
            continue
        if application.status not in {"draft", "submitted", "in_review"}:
            continue  # Do not reset a scenario changed by a user.
        expected = [doc for doc in document_source if doc["application_id"] == application.id]
        current = latest_documents(db, application.id)
        actual_count = db.scalar(select(func.count()).select_from(DocumentVersion).where(DocumentVersion.application_id == application.id)) or 0
        if actual_count < len(expected) or any(doc.status in {"queued", "processing"} for doc in current.values()):
            pending.append(f"{application.id}: documents still processing")
            continue
        client = db.get(User, application.client_id)
        if application.status == "draft" and target != "draft":
            transition(db, application, client, "submit")
            advanced += 1
        if application.status == "submitted" and target in {"in_review", "changes_requested", "approved"}:
            transition(db, application, reviewer, "begin_review")
            advanced += 1
        if application.status == "in_review" and target == "changes_requested":
            transition(db, application, reviewer, "request_changes", "Please check the current documents and provide a corrected version where needed.")
            advanced += 1
        if application.status == "in_review" and target == "approved":
            transition(db, application, reviewer, "approve")
            advanced += 1
    return advanced, pending


if __name__ == "__main__":
    if os.getenv("DEMO_MODE") != "1":
        raise SystemExit("Set DEMO_MODE=1 to advance fictional local demo scenarios")
    deadline = time.monotonic() + 120
    total_advanced = 0
    while True:
        with Session(get_engine(), expire_on_commit=False) as session:
            advanced, pending = seed_workflow(session)
        total_advanced += advanced
        if not pending:
            print(f"Advanced {total_advanced} fictional workflow steps")
            break
        if time.monotonic() >= deadline:
            raise SystemExit("Document processing did not finish: " + "; ".join(pending))
        time.sleep(2)

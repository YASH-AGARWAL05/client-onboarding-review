"""Explicit, idempotent seed for local fictional demo data only."""

import json
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import password_hash
from app.db import get_engine
from app.models import Application, AuditEvent, User, Workspace

WORKSPACE_ID = "00000000-0000-4000-8000-000000000001"
DEMO_PASSWORD = "DemoPass!2026"
DEMO_USERS = (
    ("00000000-0000-4000-8000-000000000011", "alex@northstar.example.test", "Alex Rowan", "client"),
    ("00000000-0000-4000-8000-000000000012", "morgan@brightline.example.test", "Morgan Ellis", "client"),
    ("00000000-0000-4000-8000-000000000013", "reviewer@intake.example.test", "Samir Patel", "reviewer"),
    ("00000000-0000-4000-8000-000000000014", "priya@cedar.example.test", "Priya Shah", "client"),
    ("00000000-0000-4000-8000-000000000015", "leo@harbour.example.test", "Leo Grant", "client"),
    ("00000000-0000-4000-8000-000000000016", "nina@stonebridge.example.test", "Nina Wells", "client"),
)


def seed(db: Session) -> None:
    if db.get(Workspace, WORKSPACE_ID) is None:
        db.add(Workspace(id=WORKSPACE_ID, name="Intake Fictional Consultancy"))
        db.flush()
    for user_id, email, name, role in DEMO_USERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(id=user_id, workspace_id=WORKSPACE_ID, email=email, display_name=name, role=role, password_hash=password_hash.hash(DEMO_PASSWORD)))
    db.flush()
    clients = {user.email: user.id for user in db.scalars(select(User).where(User.workspace_id == WORKSPACE_ID))}
    source = Path(__file__).resolve().parents[1] / "data" / "demo_applications.json"
    items = json.loads(source.read_text())
    for item in items:
        if db.get(Application, item["id"]) is None:
            fields = {key: value for key, value in item.items() if key not in {"client_email", "demo_case"}}
            if int(item["id"][-3:]) >= 104:
                fields["status"] = "draft"  # Later advanced by seed_workflow through real checks.
            db.add(Application(**fields, workspace_id=WORKSPACE_ID, client_id=clients[item["client_email"]], demo_case=item["demo_case"]))
    db.flush()
    for item in items:
        existing = db.scalar(select(AuditEvent).where(AuditEvent.application_id == item["id"], AuditEvent.event_type == "application.seeded"))
        if existing is None:
            db.add(AuditEvent(workspace_id=WORKSPACE_ID, application_id=item["id"], actor_id=clients[item["client_email"]],
                              event_type="application.seeded", detail="Fictional sample"))
    db.commit()


if __name__ == "__main__":
    if os.getenv("DEMO_MODE") != "1":
        raise SystemExit("Set DEMO_MODE=1 to seed fictional local demo data")
    with Session(get_engine()) as session:
        seed(session)
    print("Fictional demo users and applications are present")

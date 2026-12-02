"""A few fictional conversation examples for the local reviewer workspace."""

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import Application, AuditEvent, Comment, User
from app.notifications import notify_reviewers, notify_user

EXAMPLES = (
    ("00000000-0000-4000-8000-000000000201", "00000000-0000-4000-8000-000000000106", "leo@harbour.example.test", "The invoice uses our older trading name. Please let me know which evidence would help confirm it."),
    ("00000000-0000-4000-8000-000000000202", "00000000-0000-4000-8000-000000000106", "reviewer@intake.example.test", "Please upload a replacement invoice showing the current company name, or explain the difference in this thread."),
    ("00000000-0000-4000-8000-000000000203", "00000000-0000-4000-8000-000000000112", "alex@northstar.example.test", "A revised invoice is attached. I will resubmit after checking the details."),
)


def seed_discussion(db: Session) -> int:
    created = 0
    for comment_id, application_id, email, body in EXAMPLES:
        if db.get(Comment, comment_id) is not None:
            continue
        application = db.get(Application, application_id)
        actor = db.scalar(select(User).where(User.email == email))
        if application is None or actor is None:
            continue
        db.add(Comment(id=comment_id, application_id=application_id, actor_id=actor.id, body=body))
        db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application_id,
                          actor_id=actor.id, event_type="comment.posted", detail=body[:300]))
        if actor.role == "client":
            notify_reviewers(db, application, "comment.posted", "New client comment", f"{actor.display_name} commented on {application.company_name}.")
        else:
            notify_user(db, application.client_id, application, "comment.posted", "New reviewer comment", f"{actor.display_name} commented on {application.company_name}.")
        created += 1
    db.commit()
    return created


if __name__ == "__main__":
    if os.getenv("DEMO_MODE") != "1":
        raise SystemExit("Set DEMO_MODE=1 to add fictional local demo comments")
    with Session(get_engine()) as session:
        count = seed_discussion(session)
    print(f"Added {count} fictional comments")

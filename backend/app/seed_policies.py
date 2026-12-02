"""Explicit, version-aware seeding of fictional internal policy content."""

import hashlib
import json
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.indexing import index_policy_resilient
from app.models import PolicyDocument
from app.providers import embedding_provider


def seed_policies(db: Session, *, with_embeddings: bool = False) -> int:
    source = Path(__file__).resolve().parents[1] / "data" / "policies.json"
    provider = embedding_provider() if with_embeddings else None
    created = 0
    for item in json.loads(source.read_text()):
        content = item["content"].strip()
        digest = hashlib.sha256(content.encode()).hexdigest()
        current = db.scalar(select(PolicyDocument).where(PolicyDocument.slug == item["slug"], PolicyDocument.version == item["version"]))
        if current is None:
            current = PolicyDocument(slug=item["slug"], version=item["version"], title=item["title"], content=content, content_sha256=digest)
            db.add(current)
            db.flush()
            created += 1
        elif current.content_sha256 != digest or current.title != item["title"]:
            raise ValueError(f"Policy {item['slug']} v{item['version']} changed without a new version")
        older = db.scalars(select(PolicyDocument).where(PolicyDocument.slug == item["slug"], PolicyDocument.version != item["version"])).all()
        if any(row.version > item["version"] for row in older):
            raise ValueError(f"Policy {item['slug']} cannot return to an older version")
        for row in older:
            row.current = False
        current.current = True
        index_policy_resilient(db, current, provider)
    db.commit()
    return created


if __name__ == "__main__":
    if os.getenv("DEMO_MODE") != "1":
        raise SystemExit("Set DEMO_MODE=1 to seed fictional local policies")
    with Session(get_engine()) as session:
        count = seed_policies(session, with_embeddings=True)
    print(f"Created {count} fictional policy documents")

"""Labelled source-retrieval evaluation; no generated answers are scored."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import User
from app.retrieval import search_evidence


def evaluate(db: Session) -> dict:
    source = Path(__file__).resolve().parents[1] / "data" / "retrieval_cases.json"
    actor = db.scalar(select(User).where(User.email == "reviewer@intake.example.test"))
    if actor is None:
        raise ValueError("Seed the fictional reviewer before evaluating retrieval")
    cases = []
    labels = json.loads(source.read_text())
    for item in labels:
        result = search_evidence(db, actor, item["query"], scope=item["scope"],
                                 application_id=item.get("application_id"),
                                 document_type=item.get("document_type"), limit=5)
        if item.get("expected_empty"):
            hit = not result.sources
        elif "expected_source_prefix" in item:
            hit = any(row["source_id"].startswith(item["expected_source_prefix"]) for row in result.sources)
        else:
            hit = any(item["expected_excerpt"] in row["excerpt"] for row in result.sources)
        cases.append({"id": item["id"], "hit_at_5": hit,
                      "returned_source_ids": [row["source_id"] for row in result.sources]})
    positive = [row for row, label in zip(cases, labels, strict=True) if not label.get("expected_empty")]
    abstention = [row for row, label in zip(cases, labels, strict=True) if label.get("expected_empty")]
    return {"evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "keyword without provider credentials", "k": 5,
            "cases": cases, "passed": sum(row["hit_at_5"] for row in cases), "total": len(cases),
            "retrieval_recall_at_5": {"hits": sum(row["hit_at_5"] for row in positive), "labelled_relevant_cases": len(positive)},
            "missing_evidence_abstention": {"passed": sum(row["hit_at_5"] for row in abstention), "cases": len(abstention)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with Session(get_engine()) as session:
        result = evaluate(session)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    print(rendered)

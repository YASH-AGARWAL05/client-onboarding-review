"""Score deterministic document findings against independently labelled demo cases."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_engine
from app.document_rules import latest_documents, validate_application
from app.models import Application, ValidationFlag

LABELS = Path(__file__).resolve().parents[1] / "data" / "validation_cases.json"


def classify(db: Session, application: Application) -> tuple[str, list[str]]:
    documents = latest_documents(db, application.id)
    flags = sorted({flag.code for flag in db.scalars(select(ValidationFlag).where(
        ValidationFlag.application_id == application.id, ValidationFlag.active.is_(True), ValidationFlag.status == "open",
    ))})
    if "company_name_discrepancy" in flags:
        return "company_name_conflict", flags
    if "registration_number_conflict" in flags:
        return "registration_conflict", flags
    if "invoice" not in documents:
        return "missing_invoice", flags
    if any(document.status == "failed" for document in documents.values()):
        return "unreadable_document", flags
    return "ready" if validate_application(db, application).can_approve else "other_blocker", flags


def evaluate(db: Session) -> dict:
    rows = []
    for label in json.loads(LABELS.read_text()):
        application_id = f"00000000-0000-4000-8000-{label['number']:012d}"
        application = db.get(Application, application_id)
        if application is None:
            raise ValueError(f"Missing labelled application {label['number']}")
        actual, flags = classify(db, application)
        rows.append({"number": label["number"], "expected": label["outcome"], "actual": actual,
                     "expected_flag_codes": label["flag_codes"], "actual_flag_codes": flags,
                     "passed": actual == label["outcome"] and flags == label["flag_codes"]})
    return {"evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "deterministic seeded document processing", "cases": rows,
            "passed": sum(row["passed"] for row in rows), "total": len(rows)}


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

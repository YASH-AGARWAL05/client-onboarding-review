"""Controlled citation-format probes; support labels expose semantic limits."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from app.answers import answer_from_sources

LABELS = Path(__file__).resolve().parents[1] / "data" / "citation_cases.json"
POLICY = {"source_id": "policy:approval:v1:c0", "source_kind": "policy",
          "excerpt": "Approval requires current completed documents. A reviewer checks discrepancies."}
DOCUMENT = {"source_id": "document:fixture:v1:p1:c0", "source_kind": "document",
            "excerpt": "Invoice Number: INV-101-01\nCompany Name: Northstar Consulting Ltd"}
SNAPSHOT = {"source_id": "application:fixture:v1", "source_kind": "application",
            "excerpt": "Application status: submitted"}


class ControlledProvider:
    model = "controlled-fixture-no-network"

    def __init__(self, label: dict):
        self.label = label

    def generate(self, _instructions: str, _prompt: str) -> str:
        item = self.label
        return json.dumps({"claims": [{"kind": item["kind"], "text": item["claim"],
                "source_ids": [item["source_id"]], "source_quotes": {item["source_id"]: item["quote"]}}]})


def evaluate() -> dict:
    rows = []
    for label in json.loads(LABELS.read_text()):
        evidence = [] if label["id"] == "missing-evidence" else [POLICY, DOCUMENT]
        result = answer_from_sources("What does the evidence show?", SNAPSHOT, evidence, "fixture", provider=ControlledProvider(label))
        rows.append({"id": label["id"], "expected_status": label["expected_status"],
                     "actual_status": result["status"], "claim_supported_by_passage_label": label["claim_supported"],
                     "passed": result["status"] == label["expected_status"]})
    generated = [row for row in rows if row["actual_status"] == "generated"]
    invalid = [row for row in rows if row["expected_status"] == "invalid_citations"]
    missing = [row for row in rows if row["expected_status"] == "missing_evidence"]
    return {"evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "controlled generated text; no model or network calls", "cases": rows,
            "expected_status_passed": sum(row["passed"] for row in rows), "total": len(rows),
            "invalid_identifier_or_quote_rejected": {"passed": sum(row["passed"] for row in invalid), "cases": len(invalid)},
            "missing_evidence_abstention": {"passed": sum(row["passed"] for row in missing), "cases": len(missing)},
            "generated_claim_support_by_label": {"supported": sum(row["claim_supported_by_passage_label"] for row in generated),
                                                  "generated": len(generated)},
            "limitation": "An exact quote and valid source ID do not establish that a claim follows from its passage."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(evaluate(), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered)
    print(rendered)

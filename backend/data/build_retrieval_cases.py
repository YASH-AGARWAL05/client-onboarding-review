"""Create labelled source-retrieval cases from fictional policy and document data."""

import json
from pathlib import Path

ROOT = Path(__file__).parent
base = json.loads((ROOT / "retrieval_cases.json").read_text())[:8]
for case in base:
    if case["id"] == "document-conflict":
        case.update(query="Riverton Advisory", application_id="00000000-0000-4000-8000-000000000104", expected_excerpt="RV-40222")
policies = [
    ("required-fields", "Which company and contact fields must an application contain?", "required-records"),
    ("required-documents", "Which company details and invoice documents are required?", "required-records"),
    ("name-variation", "How should harmless company suffix variations be treated?", "company-consistency"),
    ("registration-conflict", "What should a reviewer do when registration numbers conflict?", "company-consistency"),
    ("older-version", "Should a superseded invoice be used for approval?", "document-replacements"),
    ("reviewer-source", "Must a reviewer inspect original source evidence?", "reviewer-responsibilities"),
    ("request-reason", "What reason is required when requesting a correction?", "correction-requests"),
    ("approval-blockers", "Can an application be approved with unresolved discrepancies?", "approval-requirements"),
    ("missing-text", "How is an unreadable scanned document handled?", "unreadable-evidence"),
    ("citation-source", "How should a review answer cite source passages?", "source-and-citation"),
]
for case_id, query, slug in policies:
    base.append({"id": f"policy-{case_id}", "query": query, "scope": "policy", "expected_source_prefix": f"policy:{slug}:"})

documents = json.loads((ROOT / "demo_documents.json").read_text())
for number in range(104, 121):
    if number == 109:
        continue
    app_id = f"00000000-0000-4000-8000-{number:012d}"
    invoices = [row for row in documents if row["application_id"] == app_id and row["document_type"] == "invoice"]
    current = max(invoices, key=lambda row: row.get("version", 1))
    invoice_number = current["content"].splitlines()[0].split(": ", 1)[1]
    base.append({"id": f"document-invoice-{number}", "query": invoice_number,
                 "scope": "documents", "application_id": app_id,
                 "document_type": "invoice", "expected_excerpt": invoice_number})
base.append({"id": "missing-invoice-109", "query": "invoice", "scope": "documents",
             "application_id": "00000000-0000-4000-8000-000000000109", "document_type": "invoice", "expected_empty": True})
(ROOT / "retrieval_cases.json").write_text(json.dumps(base, indent=2) + "\n")
print(f"{len(base)} labelled retrieval cases")

"""Rebuild the deterministic fictional Phase 6 source JSON files."""

import json
from pathlib import Path

ROOT = Path(__file__).parent
BASE_APPS = json.loads((ROOT / "demo_applications.json").read_text())[:3]
BASE_DOCS = json.loads((ROOT / "demo_documents.json").read_text())[:5]

# Company, registration, scenario, state, owner, service.
CASES = [
    ("Riverton Advisory Ltd", "RV-40221", "registration_conflict", "submitted", "priya@cedar.example.test", "Risk review"),
    ("Copperline Analytics Ltd", "CA-55820", "formatting_variation", "submitted", "alex@northstar.example.test", "Data operations review"),
    ("Harbour Point Partners Ltd", "HP-27104", "ambiguous_company_name", "in_review", "leo@harbour.example.test", "Supplier assessment"),
    ("Orchard Field Services Ltd", "OF-39118", "corrected_submission", "submitted", "morgan@brightline.example.test", "Process mapping"),
    ("Stonebridge Design Ltd", "SD-70341", "unreadable_scanned_pdf", "submitted", "nina@stonebridge.example.test", "Contract intake review"),
    ("Pinecrest Digital Ltd", "PD-48105", "missing_invoice", "draft", "priya@cedar.example.test", "Security process review"),
    ("Westbrook Research Ltd", "WR-11980", "approved_matching", "approved", "leo@harbour.example.test", "Research operations"),
    ("Larchwell Consulting Ltd", "LC-67209", "approved_formatting", "approved", "nina@stonebridge.example.test", "Vendor assessment"),
    ("Redfern Logistics Ltd", "RL-55062", "changes_requested_replacement", "changes_requested", "alex@northstar.example.test", "Logistics intake"),
    ("Cedar Vale Studio Ltd", "CV-18472", "changes_requested_registration", "changes_requested", "priya@cedar.example.test", "Finance controls"),
    ("Briarline Systems Ltd", "BS-99314", "registration_conflict", "in_review", "morgan@brightline.example.test", "Systems review"),
    ("Elmstead Services Ltd", "ES-43210", "matching_review", "in_review", "leo@harbour.example.test", "Service design"),
    ("Aster Works Ltd", "AW-29401", "ambiguous_company_name", "in_review", "nina@stonebridge.example.test", "Operations review"),
    ("Willow Bay Trading Ltd", "WB-61107", "replacement_history", "submitted", "alex@northstar.example.test", "Commercial review"),
    ("Brookside Planning Ltd", "BP-80816", "replacement_history", "submitted", "priya@cedar.example.test", "Planning controls"),
    ("Juniper Office Ltd", "JO-34092", "draft_with_documents", "draft", "morgan@brightline.example.test", "Office process review"),
    ("Meadowline Support Ltd", "MS-52701", "draft_replacement", "draft", "nina@stonebridge.example.test", "Support intake"),
]

CONTACTS = {
    "alex@northstar.example.test": "Alex Rowan",
    "morgan@brightline.example.test": "Morgan Ellis",
    "priya@cedar.example.test": "Priya Shah",
    "leo@harbour.example.test": "Leo Grant",
    "nina@stonebridge.example.test": "Nina Wells",
}
REPLACEMENTS = {107, 112, 113, 117, 118, 119, 120}

apps = list(BASE_APPS)
docs = list(BASE_DOCS)
for number, (company, registration, case, status, owner, service) in enumerate(CASES, start=104):
    app_id = f"00000000-0000-4000-8000-{number:012d}"
    apps.append({
        "id": app_id, "client_email": owner, "company_name": company,
        "registration_number": registration, "contact_name": CONTACTS[owner], "contact_email": owner,
        "requested_service": service,
        "service_description": f"Review the fictional {service.lower()} process for {company}.",
        "status": status, "demo_case": case,
    })
    stem = company.lower().replace(" ltd", "").replace(" ", "-")
    details_name = "Copperline Analytics Limited" if number == 105 else "Larchwell Consulting Limited" if number == 111 else company
    details_content = f"Company Name: {details_name}\nRegistration Number: {registration}"
    docs.append({"application_id": app_id, "document_type": "company_details", "version": 1,
                 "filename": f"{stem}-company.pdf" if number % 2 == 0 else f"{stem}-company.txt",
                 "content": "" if number == 108 else details_content})
    if number == 109:
        continue
    invoice_name = company
    invoice_registration = registration
    if number == 104:
        invoice_registration = "RV-40222"
    if number == 106:
        invoice_name = "Harbor Point Partners Ltd"
    if number == 107:
        invoice_name = "Orchard Fields Services Ltd"
    if number == 113:
        invoice_registration = "CV-18427"
    if number == 114:
        invoice_registration = "BS-99341"
    if number == 116:
        invoice_name = "Asterwork Ltd"
    invoice_content = f"Invoice Number: INV-{number:03d}-01\nInvoice Date: 2026-11-{(number % 18) + 2:02d}\nCompany Name: {invoice_name}\nRegistration Number: {invoice_registration}"
    docs.append({"application_id": app_id, "document_type": "invoice", "version": 1,
                 "filename": f"{stem}-invoice.txt" if number % 2 == 0 else f"{stem}-invoice.pdf",
                 "content": invoice_content})
    if number in REPLACEMENTS:
        revised_name = company
        revised_registration = registration if number != 113 else "CV-18427"
        revised = f"Invoice Number: INV-{number:03d}-02\nInvoice Date: 2026-11-28\nCompany Name: {revised_name}\nRegistration Number: {revised_registration}"
        docs.append({"application_id": app_id, "document_type": "invoice", "version": 2,
                     "filename": f"{stem}-invoice-replacement.pdf" if number % 2 == 0 else f"{stem}-invoice-replacement.txt",
                     "content": revised})

(ROOT / "demo_applications.json").write_text(json.dumps(apps, indent=2) + "\n")
(ROOT / "demo_documents.json").write_text(json.dumps(docs, indent=2) + "\n")
print(f"{len(apps)} applications, {len(docs)} document files")

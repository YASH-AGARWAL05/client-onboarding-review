"""Version selection, discrepancy flags and document-aware workflow gates."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.document_processing import normalize_company_name, normalize_registration
from app.models import Application, DocumentVersion, ExtractedField, ValidationFlag
from app.schemas import ValidationOut

REQUIRED_DOCUMENTS = ("company_details", "invoice")
FIELD_LABELS = {
    "company_name": "Company name", "registration_number": "Company registration number",
    "contact_name": "Contact name", "contact_email": "Contact email",
    "requested_service": "Requested service", "service_description": "Service description",
}


def latest_documents(db: Session, application_id: str) -> dict[str, DocumentVersion]:
    versions = db.scalars(
        select(DocumentVersion).where(DocumentVersion.application_id == application_id)
        .order_by(DocumentVersion.document_type, DocumentVersion.version.desc())
    ).all()
    return {document.document_type: document for document in reversed(versions)}


def extracted_map(db: Session, document: DocumentVersion) -> dict[str, ExtractedField]:
    return {field.field_name: field for field in db.scalars(select(ExtractedField).where(ExtractedField.document_id == document.id))}


def rebuild_discrepancy_flags(db: Session, application: Application) -> None:
    for flag in db.scalars(select(ValidationFlag).where(ValidationFlag.application_id == application.id, ValidationFlag.active.is_(True))):
        flag.active = False
    documents = latest_documents(db, application.id)
    current = {key: value for key, value in documents.items() if value.status == "completed"}
    fields = {key: extracted_map(db, value) for key, value in current.items()}
    company = fields.get("company_details", {})
    invoice = fields.get("invoice", {})

    def add(code: str, message: str, source: DocumentVersion | None, comparison: DocumentVersion | None = None) -> None:
        db.add(ValidationFlag(application_id=application.id, code=code, message=message, status="open", active=True, source_document_id=source.id if source else None, comparison_document_id=comparison.id if comparison else None))

    for kind, values in fields.items():
        document = current[kind]
        extracted_name = values.get("company_name")
        if extracted_name and normalize_company_name(extracted_name.value) != normalize_company_name(application.company_name):
            add("company_name_discrepancy", f"Company names differ between application and {kind.replace('_', ' ')}", document)
        extracted_number = values.get("registration_number")
        if extracted_number and normalize_registration(extracted_number.value) != normalize_registration(application.registration_number):
            add("registration_number_conflict", f"Registration numbers differ between application and {kind.replace('_', ' ')}", document)
    if "company_details" in current and "invoice" in current:
        left_name, right_name = company.get("company_name"), invoice.get("company_name")
        if left_name and right_name and normalize_company_name(left_name.value) != normalize_company_name(right_name.value):
            add("company_name_discrepancy", "Company names differ between company details and invoice", current["company_details"], current["invoice"])
        left_number, right_number = company.get("registration_number"), invoice.get("registration_number")
        if left_number and right_number and normalize_registration(left_number.value) != normalize_registration(right_number.value):
            add("registration_number_conflict", "Registration numbers differ between company details and invoice", current["company_details"], current["invoice"])


def validate_application(db: Session, application: Application) -> ValidationOut:
    submit_blockers = [f"{label} is required" for field, label in FIELD_LABELS.items() if not getattr(application, field).strip()]
    if application.contact_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", application.contact_email.strip()):
        submit_blockers.append("Contact email is invalid")
    documents = latest_documents(db, application.id)
    for kind in REQUIRED_DOCUMENTS:
        if kind not in documents:
            submit_blockers.append(f"{kind.replace('_', ' ').capitalize()} document is required")
    approval_blockers = list(submit_blockers)
    for kind in REQUIRED_DOCUMENTS:
        document = documents.get(kind)
        if document and document.status != "completed":
            approval_blockers.append(f"{kind.replace('_', ' ').capitalize()} document processing is {document.status}")
        if document and document.status == "completed":
            extracted = extracted_map(db, document)
            required = ("company_name", "registration_number") if kind == "company_details" else ("company_name", "invoice_number")
            for field in required:
                if field not in extracted:
                    approval_blockers.append(f"{kind.replace('_', ' ').capitalize()} has no extracted {field.replace('_', ' ')}")
    for flag in db.scalars(select(ValidationFlag).where(ValidationFlag.application_id == application.id, ValidationFlag.active.is_(True), ValidationFlag.status == "open")):
        approval_blockers.append(flag.message)
    return ValidationOut(
        can_submit=not submit_blockers,
        can_approve=not approval_blockers,
        submit_blockers=submit_blockers,
        approval_blockers=approval_blockers,
        blockers=approval_blockers,
    )

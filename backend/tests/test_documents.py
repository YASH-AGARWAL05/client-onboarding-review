
from app.db import get_db
from app.main import app
from app.seed import DEMO_PASSWORD
from app.seed_documents import content_bytes
from app.storage import LocalStorage, get_storage
from app.worker import process_document


def sign_in(client, email):
    response = client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def new_application(client, headers):
    response = client.post("/applications", headers=headers, json={
        "company_name": "Northstar Consulting Ltd", "registration_number": "NS-10482",
        "contact_name": "Alex Rowan", "contact_email": "alex@northstar.example.test",
        "requested_service": "Operations review", "service_description": "A fictional review.",
    })
    assert response.status_code == 201
    return response.json()["id"]


def upload(client, application_id, headers, kind, filename, content):
    version = client.get(f"/applications/{application_id}").json()["version"]
    return client.post(f"/applications/{application_id}/documents", headers=headers,
                       data={"document_type": kind, "expected_version": version},
                       files={"file": (filename, content)})


def process(ids, storage):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        for document_id in ids:
            process_document(document_id, db=db, storage=storage)
    finally:
        generator.close()


def test_matching_replacement_and_approval(client, monkeypatch, tmp_path):
    storage = LocalStorage(tmp_path)
    app.dependency_overrides[get_storage] = lambda: storage
    queued = []
    monkeypatch.setattr("app.documents_api.enqueue_document", queued.append)
    client_headers = sign_in(client, "alex@northstar.example.test")
    application_id = new_application(client, client_headers)
    company = upload(client, application_id, client_headers, "company_details", "company.pdf", content_bytes("company.pdf", "Company Name: Northstar Consulting Ltd\nRegistration Number: NS-10482"))
    invoice = upload(client, application_id, client_headers, "invoice", "invoice.txt", b"Company Name: Northstar Consulting Limited\nRegistration Number: NS10482\nInvoice Number: INV-1")
    assert company.status_code == invoice.status_code == 201
    assert client.get(f"/applications/{application_id}/validation").json()["can_submit"] is True
    process(queued, storage)
    assert client.get(f"/applications/{application_id}/validation").json()["can_approve"] is True
    assert client.get(f"/applications/{application_id}/flags").json() == []
    assert client.get(f"/documents/{company.json()['id']}/download").content.startswith(b"%PDF-")
    submit_version = client.get(f"/applications/{application_id}").json()["version"]
    assert client.post(f"/applications/{application_id}/submit", headers=client_headers, json={"expected_version": submit_version}).status_code == 200
    reviewer_headers = sign_in(client, "reviewer@intake.example.test")
    review_version = client.get(f"/applications/{application_id}").json()["version"]
    assert client.post(f"/applications/{application_id}/begin-review", headers=reviewer_headers, json={"expected_version": review_version}).status_code == 200
    approval_version = client.get(f"/applications/{application_id}").json()["version"]
    assert client.post(f"/applications/{application_id}/approve", headers=reviewer_headers, json={"expected_version": approval_version}).json()["status"] == "approved"
    process(queued, storage)
    assert len(client.get(f"/applications/{application_id}/documents").json()[0]["fields"]) > 0


def test_conflict_correction_and_version_history(client, monkeypatch, tmp_path):
    storage = LocalStorage(tmp_path)
    app.dependency_overrides[get_storage] = lambda: storage
    queued = []
    monkeypatch.setattr("app.documents_api.enqueue_document", queued.append)
    client_headers = sign_in(client, "alex@northstar.example.test")
    application_id = new_application(client, client_headers)
    first = upload(client, application_id, client_headers, "company_details", "company.txt", b"Company Name: Northstar Consulting Ltd\nRegistration Number: NS-10482")
    invoice = upload(client, application_id, client_headers, "invoice", "invoice.txt", b"Company Name: Northlane Consulting Ltd\nRegistration Number: NS-10482\nInvoice Number: INV-2")
    process(queued, storage)
    flags = client.get(f"/applications/{application_id}/flags").json()
    assert any(flag["code"] == "company_name_discrepancy" for flag in flags)
    assert client.get(f"/applications/{application_id}/validation").json()["can_approve"] is False
    version = client.get(f"/applications/{application_id}").json()["version"]
    assert client.post(f"/applications/{application_id}/submit", headers=client_headers, json={"expected_version": version}).status_code == 200
    reviewer_headers = sign_in(client, "reviewer@intake.example.test")
    version = client.get(f"/applications/{application_id}").json()["version"]
    client.post(f"/applications/{application_id}/begin-review", headers=reviewer_headers, json={"expected_version": version})
    version = client.get(f"/applications/{application_id}").json()["version"]
    correction = client.post(f"/applications/{application_id}/corrections", headers=reviewer_headers, json={"expected_version": version, "document_id": invoice.json()["id"], "field_name": "company_name", "corrected_value": "Northstar Consulting Ltd", "reason": "Confirmed against registered details"})
    assert correction.status_code == 201
    assert client.get(f"/applications/{application_id}/validation").json()["can_approve"] is False
    for flag in client.get(f"/applications/{application_id}/flags").json():
        if flag["active"] and flag["status"] == "open":
            version = client.get(f"/applications/{application_id}").json()["version"]
            assert client.post(f"/applications/{application_id}/flags/{flag['id']}/resolve", headers=reviewer_headers, json={"expected_version": version, "status": "resolved", "reason": "Checked the original document and recorded correction"}).status_code == 200
    assert client.get(f"/applications/{application_id}/validation").json()["can_approve"] is True
    version = client.get(f"/applications/{application_id}").json()["version"]
    assert client.post(f"/applications/{application_id}/request-changes", headers=reviewer_headers, json={"expected_version": version, "reason": "Replace the invoice."}).status_code == 200
    client_headers = sign_in(client, "alex@northstar.example.test")
    replacement = upload(client, application_id, client_headers, "invoice", "new-invoice.txt", b"Company Name: Northstar Consulting Ltd\nRegistration Number: NS-10482\nInvoice Number: INV-2")
    assert replacement.json()["version"] == 2
    process([replacement.json()["id"]], storage)
    documents = client.get(f"/applications/{application_id}/documents").json()
    assert len(documents) == 3 and any(item["id"] == invoice.json()["id"] and not item["is_current"] for item in documents)
    assert any(not flag["active"] for flag in client.get(f"/applications/{application_id}/flags").json())
    assert first.json()["id"] != replacement.json()["id"]


def test_missing_unreadable_retry_and_scope(client, monkeypatch, tmp_path):
    storage = LocalStorage(tmp_path)
    app.dependency_overrides[get_storage] = lambda: storage
    queued = []
    monkeypatch.setattr("app.documents_api.enqueue_document", queued.append)
    client_headers = sign_in(client, "alex@northstar.example.test")
    application_id = new_application(client, client_headers)
    unreadable = upload(client, application_id, client_headers, "company_details", "bad.pdf", b"%PDF-1.7\ninvalid")
    assert unreadable.status_code == 201
    process(queued, storage)
    row = client.get(f"/applications/{application_id}/documents").json()[0]
    assert row["status"] == "failed" and row["error_message"]
    validation = client.get(f"/applications/{application_id}/validation").json()
    assert "Invoice document is required" in validation["submit_blockers"]
    other_headers = sign_in(client, "morgan@brightline.example.test")
    assert client.get(f"/documents/{row['id']}/download").status_code == 404
    assert client.get(f"/applications/{application_id}/documents").status_code == 404
    assert client.post(f"/documents/{row['id']}/retry", headers=other_headers).status_code == 403
    reviewer_headers = sign_in(client, "reviewer@intake.example.test")
    assert client.post(f"/documents/{row['id']}/retry", headers=reviewer_headers).status_code == 200
    process([row["id"]], storage)
    assert client.get(f"/applications/{application_id}/documents").json()[0]["processing_attempts"] == 2

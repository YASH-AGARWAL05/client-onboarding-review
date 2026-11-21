
from app.auth import password_hash
from app.db import get_db
from app.main import app
from app.models import User, Workspace
from app.seed import DEMO_PASSWORD

MATCHING_ID = "00000000-0000-4000-8000-000000000101"
CONFLICT_ID = "00000000-0000-4000-8000-000000000102"


def sign_in(client, email):
    response = client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200
    return response.json()["csrf_token"]


def test_login_session_csrf_and_logout(client):
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/login", json={"email": "alex@northstar.example.test", "password": "wrong"}).status_code == 401
    csrf = sign_in(client, "alex@northstar.example.test")
    assert client.get("/auth/me").json()["user"]["role"] == "client"
    assert client.post("/applications", json={}).status_code == 403
    assert client.post("/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_draft_edit_validation_and_stale_write(client):
    csrf = sign_in(client, "alex@northstar.example.test")
    headers = {"X-CSRF-Token": csrf}
    draft = client.post("/applications", json={"company_name": "New Sample Ltd"}, headers=headers)
    assert draft.status_code == 201
    application_id = draft.json()["id"]
    assert draft.json()["status"] == "draft"
    fields = {
        "company_name": "New Sample Ltd", "registration_number": "NS-555",
        "contact_name": "Alex Rowan", "contact_email": "alex@northstar.example.test",
        "requested_service": "Process review", "service_description": "A fictional review.",
        "expected_version": 1,
    }
    edited = client.patch(f"/applications/{application_id}", json=fields, headers=headers)
    assert edited.status_code == 200
    assert edited.json()["version"] == 2
    assert client.patch(f"/applications/{application_id}", json=fields, headers=headers).status_code == 409
    validation = client.get(f"/applications/{application_id}/validation").json()
    assert validation["can_submit"] is False
    assert "Invoice document is required" in validation["blockers"]
    submit = client.post(f"/applications/{application_id}/submit", json={"expected_version": 2}, headers=headers)
    assert submit.status_code == 422
    assert client.get(f"/applications/{application_id}").json()["status"] == "draft"


def test_cross_client_record_scope(client):
    csrf = sign_in(client, "alex@northstar.example.test")
    assert client.get(f"/applications/{CONFLICT_ID}").status_code == 404
    assert client.get(f"/applications/{CONFLICT_ID}/validation").status_code == 404
    assert client.get(f"/applications/{CONFLICT_ID}/decisions").status_code == 404
    payload = {key: client.get(f"/applications/{MATCHING_ID}").json()[key] for key in ("company_name", "registration_number", "contact_name", "contact_email", "requested_service", "service_description")}
    assert client.patch(f"/applications/{CONFLICT_ID}", json={**payload, "expected_version": 1}, headers={"X-CSRF-Token": csrf}).status_code == 404
    items = client.get("/applications").json()["items"]
    assert CONFLICT_ID not in [item["id"] for item in items]
    assert MATCHING_ID in [item["id"] for item in items]


def test_reviewer_cannot_cross_workspace(client):
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    db.add(Workspace(id="00000000-0000-4000-8000-000000000099", name="Other Fictional Workspace"))
    db.add(User(id="00000000-0000-4000-8000-000000000098", workspace_id="00000000-0000-4000-8000-000000000099", email="other-reviewer@example.test", display_name="Other Reviewer", role="reviewer", password_hash=password_hash.hash(DEMO_PASSWORD)))
    db.commit()
    generator.close()
    csrf = sign_in(client, "other-reviewer@example.test")
    assert client.get(f"/applications/{MATCHING_ID}").status_code == 404
    assert client.get("/applications").json()["total"] == 0
    assert client.post(f"/applications/{MATCHING_ID}/begin-review", json={"expected_version": 1}, headers={"X-CSRF-Token": csrf}).status_code == 404


def test_reviewer_transitions_reason_and_approval_blocker(client):
    client_csrf = sign_in(client, "alex@northstar.example.test")
    assert client.post(f"/applications/{MATCHING_ID}/begin-review", json={"expected_version": 1}, headers={"X-CSRF-Token": client_csrf}).status_code == 403
    reviewer_csrf = sign_in(client, "reviewer@intake.example.test")
    headers = {"X-CSRF-Token": reviewer_csrf}
    assert client.post("/applications", json={}, headers=headers).status_code == 403
    started = client.post(f"/applications/{MATCHING_ID}/begin-review", json={"expected_version": 1}, headers=headers)
    assert started.status_code == 200
    assert started.json()["status"] == "in_review"
    assert client.post(f"/applications/{MATCHING_ID}/begin-review", json={"expected_version": 1}, headers=headers).status_code == 409
    assert client.post(f"/applications/{MATCHING_ID}/approve", json={"expected_version": 2}, headers=headers).status_code == 422
    assert client.post(f"/applications/{MATCHING_ID}/request-changes", json={"expected_version": 2, "reason": "  "}, headers=headers).status_code == 422
    changed = client.post(f"/applications/{MATCHING_ID}/request-changes", json={"expected_version": 2, "reason": "Provide current company details."}, headers=headers)
    assert changed.status_code == 200
    assert changed.json()["status"] == "changes_requested"
    decisions = client.get(f"/applications/{MATCHING_ID}/decisions").json()
    assert [row["action"] for row in decisions] == ["request_changes", "begin_review"]
    assert decisions[0]["actor_name"] == "Samir Patel"
    assert decisions[0]["created_at"]
    assert client.post(f"/applications/{MATCHING_ID}/approve", json={"expected_version": 3}, headers=headers).status_code == 409
    client_csrf = sign_in(client, "alex@northstar.example.test")
    assert client.post(f"/applications/{MATCHING_ID}/submit", json={"expected_version": 3}, headers={"X-CSRF-Token": client_csrf}).status_code == 422
    other_csrf = sign_in(client, "morgan@brightline.example.test")
    original = client.get(f"/applications/{CONFLICT_ID}").json()
    payload = {key: original[key] for key in ("company_name", "registration_number", "contact_name", "contact_email", "requested_service", "service_description")}
    assert client.patch(f"/applications/{CONFLICT_ID}", json={**payload, "expected_version": 1}, headers={"X-CSRF-Token": other_csrf}).status_code == 409

import json
from pathlib import Path

from app.db import get_db
from app.main import app
from app.seed import DEMO_PASSWORD
from app.seed_policies import seed_policies

MATCHING_ID = "00000000-0000-4000-8000-000000000101"
CONFLICT_ID = "00000000-0000-4000-8000-000000000102"


def sign_in(client, email):
    response = client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def db_session():
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    return generator, db


def test_dashboard_counts_are_real_and_scoped(client):
    sign_in(client, "reviewer@intake.example.test")
    reviewer = client.get("/dashboard/summary").json()
    assert reviewer["total"] == 20
    assert sum(reviewer["by_status"].values()) == 20
    sign_in(client, "alex@northstar.example.test")
    alex = client.get("/dashboard/summary").json()
    assert 0 < alex["total"] < reviewer["total"]
    assert sum(alex["by_status"].values()) == alex["total"]
    assert client.get("/applications", params={"sort": "company", "direction": "asc"}).status_code == 200
    names = [item["company_name"] for item in client.get("/applications", params={"sort": "company", "direction": "asc", "limit": 100}).json()["items"]]
    assert names == sorted(names)
    assert client.get("/applications", params={"sort": "made_up"}).status_code == 422


def test_comments_notifications_and_activity_are_scoped(client):
    client_headers = sign_in(client, "alex@northstar.example.test")
    assert client.post(f"/applications/{MATCHING_ID}/comments", json={"body": "Please check the invoice."}).status_code == 403
    created = client.post(f"/applications/{MATCHING_ID}/comments", headers=client_headers, json={"body": "Please check the invoice."})
    assert created.status_code == 201
    assert client.post(f"/applications/{CONFLICT_ID}/comments", headers=client_headers, json={"body": "Other client"}).status_code == 404
    assert client.get(f"/applications/{MATCHING_ID}/comments").json()[0]["body"] == "Please check the invoice."
    assert any(row["event_type"] == "comment.posted" for row in client.get(f"/applications/{MATCHING_ID}/activity").json())
    reviewer_headers = sign_in(client, "reviewer@intake.example.test")
    notes = client.get("/notifications").json()
    assert len(notes) == 1 and notes[0]["event_type"] == "comment.posted"
    assert client.get("/dashboard/summary").json()["unread_notifications"] == 1
    assert client.post(f"/notifications/{notes[0]['id']}/read", headers=reviewer_headers).status_code == 200
    assert client.get("/dashboard/summary").json()["unread_notifications"] == 0
    assert client.post(f"/applications/{MATCHING_ID}/comments", headers=reviewer_headers, json={"body": "I will review it."}).status_code == 201
    sign_in(client, "morgan@brightline.example.test")
    assert client.get(f"/applications/{MATCHING_ID}/comments").status_code == 404
    assert client.get(f"/applications/{MATCHING_ID}/activity").status_code == 404
    assert client.get("/notifications").json() == []
    sign_in(client, "alex@northstar.example.test")
    assert client.get("/dashboard/summary").json()["unread_notifications"] == 1
    assert client.get("/notifications", params={"unread_only": True}).json()[0]["title"] == "New reviewer comment"


def test_policy_library_reports_actual_chunks(client):
    generator, db = db_session()
    try:
        seed_policies(db)
    finally:
        generator.close()
    sign_in(client, "reviewer@intake.example.test")
    library = client.get("/policies/library")
    assert library.status_code == 200
    assert len(library.json()) == 8
    assert all(row["index_status"] == "indexed" and row["passage_count"] > 0 and row["content"] for row in library.json())
    assert all(row["vector_count"] == 0 for row in library.json())


def test_fictional_source_dataset_has_versions_and_varied_cases():
    root = Path(__file__).resolve().parents[1] / "data"
    applications = json.loads((root / "demo_applications.json").read_text())
    documents = json.loads((root / "demo_documents.json").read_text())
    cases = json.loads((root / "retrieval_cases.json").read_text())
    assert len(applications) == 20
    assert 40 <= len(documents) <= 60
    assert len({row["demo_case"] for row in applications}) >= 10
    assert {"draft", "submitted", "in_review", "changes_requested", "approved"} <= {row["status"] for row in applications}
    assert any(row.get("version") == 2 for row in documents)
    assert 30 <= len(cases) <= 40

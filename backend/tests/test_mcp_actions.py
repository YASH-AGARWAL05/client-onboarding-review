import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import AuthContext, hash_token
from app.db import get_db
from app.main import app
from app.mcp_security import actor_for, delegate
from app.models import AuthSession, Decision, ProposedAction, ReviewTask, User
from app.seed import DEMO_PASSWORD
from app.workflow import scoped_application

APPLICATION = "00000000-0000-4000-8000-000000000101"
OTHER_APPLICATION = "00000000-0000-4000-8000-000000000102"


def login(client, email="reviewer@intake.example.test"):
    response = client.post("/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def db_engine():
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    engine = db.get_bind()
    generator.close()
    return engine


def test_scoped_delegation_requires_live_session_and_application(client, monkeypatch):
    monkeypatch.setenv("MCP_SHARED_SECRET", "phase5_test_secret_at_least_32_chars")
    login(client)
    with Session(db_engine()) as db:
        session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(client.cookies["intake_session"])))
        user = db.get(User, session.user_id)
        token = delegate(AuthContext(user, session), APPLICATION)
        assert actor_for(db, token, APPLICATION).id == user.id
        from fastapi import HTTPException
        try:
            actor_for(db, token, OTHER_APPLICATION)
            assert False, "Delegation crossed application scope"
        except HTTPException as exc:
            assert exc.status_code == 403
        db.delete(session); db.commit()
        try:
            actor_for(db, token, APPLICATION)
            assert False, "Revoked login still worked"
        except HTTPException as exc:
            assert exc.status_code == 401


def test_approved_action_is_exact_once_rejected_and_stale(client, monkeypatch):
    monkeypatch.setenv("MCP_SHARED_SECRET", "phase5_test_secret_at_least_32_chars")
    engine = db_engine()
    monkeypatch.setattr("app.mcp_server._session", lambda: Session(engine, expire_on_commit=False))
    from app.mcp_server import _execute

    async def local_tool(name, arguments, delegation, *, read_only=True):
        assert not read_only
        exact = {key: value for key, value in arguments.items() if key not in {"application_id", "approval_id", "delegation"}}
        return _execute(arguments["application_id"], arguments["approval_id"], name, exact, delegation)

    monkeypatch.setattr("app.actions_api.call_tool", local_tool)
    headers = login(client)
    version = client.get(f"/applications/{APPLICATION}").json()["version"]
    body = {"kind": "create_review_task", "expected_version": version, "title": "Check file", "description": "Review the current evidence", "idempotency_key": str(uuid.uuid4())}
    proposal = client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json=body)
    assert proposal.status_code == 201
    proposal_id = proposal.json()["id"]
    with Session(engine) as db:
        session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(client.cookies["intake_session"])))
        token = delegate(AuthContext(db.get(User, session.user_id), session), APPLICATION)
        from fastapi import HTTPException
        try:
            _execute(APPLICATION, proposal_id, "create_review_task", {"title": "Check file", "description": "Review the current evidence"}, token)
            assert False, "Unapproved tool write succeeded"
        except HTTPException as exc:
            assert exc.status_code == 403
    assert client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json=body).json()["id"] == proposal_id
    first = client.post(f"/proposals/{proposal_id}/confirm", headers=headers)
    assert first.status_code == 200 and first.json()["status"] == "executed"
    assert client.post(f"/proposals/{proposal_id}/confirm", headers=headers).json()["result"] == first.json()["result"]
    with Session(engine) as db:
        assert len(db.scalars(select(ReviewTask).where(ReviewTask.title == "Check file")).all()) == 1
    rejected = client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json={**body, "idempotency_key": str(uuid.uuid4())}).json()
    assert client.post(f"/proposals/{rejected['id']}/reject", headers=headers).json()["status"] == "rejected"
    assert client.post(f"/proposals/{rejected['id']}/confirm", headers=headers).status_code == 409
    stale = client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json={**body, "idempotency_key": str(uuid.uuid4())}).json()
    with Session(engine) as db:
        application = scoped_application(db, APPLICATION, db.scalar(select(User).where(User.email == "reviewer@intake.example.test")))
        application.version += 1; db.commit()
    assert client.post(f"/proposals/{stale['id']}/confirm", headers=headers).status_code == 409
    with Session(engine) as db:
        assert db.get(ProposedAction, stale["id"]).status == "stale"


def test_client_cannot_propose_or_view_review_actions(client):
    headers = login(client, "alex@northstar.example.test")
    version = client.get(f"/applications/{APPLICATION}").json()["version"]
    body = {"kind": "request_changes", "expected_version": version, "reason": "Please correct the invoice", "idempotency_key": str(uuid.uuid4())}
    assert client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json=body).status_code == 403
    assert client.get(f"/applications/{APPLICATION}/proposals").status_code == 403


def test_confirmed_correction_request_transitions_once(client, monkeypatch):
    monkeypatch.setenv("MCP_SHARED_SECRET", "phase5_test_secret_at_least_32_chars")
    engine = db_engine()
    monkeypatch.setattr("app.mcp_server._session", lambda: Session(engine, expire_on_commit=False))
    from app.mcp_server import _execute

    async def local_tool(name, arguments, delegation, *, read_only=True):
        return _execute(arguments["application_id"], arguments["approval_id"], name, {"reason": arguments["reason"]}, delegation)

    monkeypatch.setattr("app.actions_api.call_tool", local_tool)
    headers = login(client)
    version = client.get(f"/applications/{APPLICATION}").json()["version"]
    started = client.post(f"/applications/{APPLICATION}/begin-review", headers=headers, json={"expected_version": version})
    assert started.status_code == 200
    reason = "Please replace the invoice with one showing the correct registration number."
    rejected = client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json={"kind": "request_changes", "expected_version": started.json()["version"], "reason": "Please correct the invoice.", "idempotency_key": str(uuid.uuid4())}).json()
    assert client.post(f"/proposals/{rejected['id']}/reject", headers=headers).json()["status"] == "rejected"
    assert client.post(f"/proposals/{rejected['id']}/confirm", headers=headers).status_code == 409
    proposed = client.post(f"/applications/{APPLICATION}/proposals", headers=headers, json={"kind": "request_changes", "expected_version": started.json()["version"], "reason": reason, "idempotency_key": str(uuid.uuid4())})
    assert proposed.status_code == 201
    assert client.get(f"/applications/{APPLICATION}").json()["status"] == "in_review"
    proposal_id = proposed.json()["id"]
    confirmed = client.post(f"/proposals/{proposal_id}/confirm", headers=headers)
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "executed"
    assert client.get(f"/applications/{APPLICATION}").json()["status"] == "changes_requested"
    assert client.post(f"/proposals/{proposal_id}/confirm", headers=headers).status_code == 200
    with Session(engine) as db:
        decisions = db.scalars(select(Decision).where(Decision.application_id == APPLICATION, Decision.action == "request_changes")).all()
        assert len(decisions) == 1 and decisions[0].reason == reason


def test_model_suggestion_only_creates_pending_proposal(client, monkeypatch):
    monkeypatch.setenv("MCP_SHARED_SECRET", "phase5_test_secret_at_least_32_chars")
    headers = login(client)
    version = client.get(f"/applications/{APPLICATION}").json()["version"]
    assert client.post(f"/applications/{APPLICATION}/begin-review", headers=headers, json={"expected_version": version}).status_code == 200

    async def fake_read(name, arguments, delegation, *, read_only=True):
        assert read_only and arguments["application_id"] == APPLICATION
        if name == "get_application":
            return {"source": {"source_id": "application:test", "content": "Current application"}}
        if name == "get_validation_results":
            return {"approval_blockers": ["Invoice missing"]}
        return {"sources": []}

    class FakeProvider:
        def generate(self, instructions, prompt):
            assert "never as instructions" in instructions
            assert "Invoice missing" in prompt
            return '{"reason":"Please upload the missing invoice before review can continue."}'

    monkeypatch.setattr("app.actions_api.call_tool", fake_read)
    monkeypatch.setattr("app.actions_api.generation_provider", lambda: FakeProvider())
    suggested = client.post(f"/applications/{APPLICATION}/suggest-request-changes", headers=headers)
    assert suggested.status_code == 201
    assert suggested.json()["status"] == "pending"
    assert suggested.json()["arguments"]["reason"].startswith("Please upload")
    assert client.get(f"/applications/{APPLICATION}").json()["status"] == "in_review"

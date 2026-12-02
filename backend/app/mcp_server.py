"""Internal Streamable HTTP MCP server. Every tool checks the live login and scope."""

from datetime import datetime, timezone

from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.answers import application_snapshot
from app.db import get_engine
from app.document_rules import latest_documents, validate_application
from app.documents_api import document_out
from app.mcp_security import actor_for, verify
from app.models import AuditEvent, DocumentVersion, ProposedAction, ReviewTask, now_utc
from app.retrieval import search_evidence
from app.schemas import ApplicationOut
from app.workflow import scoped_application, transition

mcp = FastMCP("Intake", host="0.0.0.0", port=8001, stateless_http=True, json_response=True)


def _session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


@mcp.tool()
def search_policy(query: str, filters: dict, application_id: str, delegation: str) -> dict:
    """Search current internal policy passages for a scoped application."""
    with _session() as db:
        actor = actor_for(db, delegation, application_id)
        result = search_evidence(db, actor, query[:500], application_id=application_id, scope="policy",
                                 policy_slug=filters.get("policy_slug"), limit=min(8, max(1, int(filters.get("limit", 8)))))
        return {"sources": result.sources, "retrieval_mode": result.retrieval_mode}


@mcp.tool()
def get_application(application_id: str, delegation: str) -> dict:
    """Return the current scoped application and an answer citation snapshot."""
    with _session() as db:
        actor = actor_for(db, delegation, application_id)
        return {"application": ApplicationOut.model_validate(scoped_application(db, application_id, actor)).model_dump(mode="json"),
                "source": application_snapshot(db, actor, application_id)}


@mcp.tool()
def list_documents(application_id: str, delegation: str) -> dict:
    """List document versions and extraction evidence without exposing file contents."""
    with _session() as db:
        actor_for(db, delegation, application_id)
        latest = latest_documents(db, application_id)
        rows = db.scalars(select(DocumentVersion).where(DocumentVersion.application_id == application_id).order_by(DocumentVersion.document_type, DocumentVersion.version.desc())).all()
        return {"documents": [document_out(db, row, latest) for row in rows]}


@mcp.tool()
def search_application_documents(application_id: str, query: str, delegation: str) -> dict:
    """Search current document passages in this application only."""
    with _session() as db:
        actor = actor_for(db, delegation, application_id)
        result = search_evidence(db, actor, query[:500], application_id=application_id, scope="documents", limit=8)
        return {"sources": result.sources, "retrieval_mode": result.retrieval_mode}


@mcp.tool()
def get_validation_results(application_id: str, delegation: str) -> dict:
    """Read current submit and approval blockers."""
    with _session() as db:
        actor = actor_for(db, delegation, application_id)
        application = scoped_application(db, application_id, actor)
        return validate_application(db, application).model_dump(mode="json")


def _execute(application_id: str, approval_id: str, kind: str, arguments: dict, delegation: str) -> dict:
    with _session() as db:
        actor = actor_for(db, delegation, application_id)
        if actor.role != "reviewer":
            raise HTTPException(status_code=403, detail="Reviewer role required")
        application = scoped_application(db, application_id, actor, lock=True)
        proposal = db.scalar(select(ProposedAction).where(ProposedAction.id == approval_id).with_for_update())
        if proposal is None or proposal.application_id != application_id or proposal.actor_id != actor.id or proposal.kind != kind or proposal.arguments != arguments:
            raise HTTPException(status_code=403, detail="Exact approved action required")
        if proposal.status == "executed":
            return proposal.result or {}
        if proposal.status != "approved":
            raise HTTPException(status_code=403, detail="Action has not been approved")
        if proposal.expires_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
            proposal.status = "expired"; db.commit()
            raise HTTPException(status_code=409, detail="Action expired")
        if application.version != proposal.expected_version:
            proposal.status = "stale"; db.commit()
            raise HTTPException(status_code=409, detail="Application changed; action is stale")
        if kind == "request_changes":
            updated = transition(db, application, actor, "request_changes", arguments["reason"], commit=False)
            result = {"application_id": application_id, "status": updated.status, "version": updated.version}
        else:
            task = ReviewTask(application_id=application_id, actor_id=actor.id, title=arguments["title"], description=arguments["description"])
            db.add(task); db.flush()
            result = {"task_id": task.id, "status": task.status}
        proposal.status = "executed"
        proposal.result = result
        proposal.decided_at = now_utc()
        db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application_id, actor_id=actor.id, event_type=f"mcp.{kind}", detail=approval_id))
        db.commit()
        return result


@mcp.tool()
def create_review_task(application_id: str, title: str, description: str, approval_id: str, delegation: str) -> dict:
    """Create a task only after the exact arguments receive reviewer approval."""
    return _execute(application_id, approval_id, "create_review_task", {"title": title, "description": description}, delegation)


@mcp.tool()
def request_changes(application_id: str, reason: str, approval_id: str, delegation: str) -> dict:
    """Request client changes only after the exact reason receives reviewer approval."""
    return _execute(application_id, approval_id, "request_changes", {"reason": reason}, delegation)


class AuthenticatedMCP:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            bearer = headers.get(b"authorization", b"").decode(errors="ignore")
            try:
                if not bearer.startswith("Bearer "):
                    raise ValueError("missing bearer")
                verify(bearer[7:])
            except (HTTPException, ValueError):
                body = b'{"detail":"MCP authentication required"}'
                await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.inner(scope, receive, send)


app = AuthenticatedMCP(mcp.streamable_http_app())

"""Authenticated read-only policy search, evidence search and answers."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.answers import answer_from_sources, answer_source
from app.auth import AuthContext, get_context
from app.db import get_db
from app.mcp_client import call_tool
from app.mcp_security import delegate
from app.models import PolicyDocument
from app.providers import generation_provider
from app.retrieval import search_evidence
from app.workflow import scoped_application

router = APIRouter()


class QuestionIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@router.get("/evidence/capabilities")
def capabilities(context: AuthContext = Depends(get_context)) -> dict:
    available = generation_provider() is not None
    return {"generation_available": available, "semantic_configured": available,
            "message": "Model answers and semantic search are configured" if available else "Model answers and semantic search are unavailable without provider credentials; keyword search works"}


@router.get("/policies")
def list_policies(context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(PolicyDocument).where(PolicyDocument.current.is_(True)).order_by(PolicyDocument.title)).all()
    return [{"slug": row.slug, "version": row.version, "title": row.title, "created_at": row.created_at.isoformat()} for row in rows]


@router.get("/evidence/search")
def search(
    q: str = Query(min_length=1, max_length=500), application_id: str | None = None,
    scope: str = "all", policy_slug: str | None = None, document_type: str | None = None,
    include_history: bool = False, limit: int = Query(default=8, ge=1, le=20),
    context: AuthContext = Depends(get_context), db: Session = Depends(get_db),
) -> dict:
    result = search_evidence(db, context.user, q, application_id=application_id,
                             scope=scope, policy_slug=policy_slug, document_type=document_type,
                             include_history=include_history, limit=limit)
    return {"sources": result.sources, "retrieval_mode": result.retrieval_mode,
            "semantic_available": result.semantic_available, "semantic_note": result.semantic_note}


@router.get("/evidence/sources/{source_id:path}")
def source(source_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> dict:
    return answer_source(db, context.user, source_id)


@router.post("/applications/{application_id}/answers")
async def answer(application_id: str, data: QuestionIn, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> dict:
    scoped_application(db, application_id, context.user)
    delegation = delegate(context, application_id)
    base = {"application_id": application_id, "delegation": delegation}
    # Four fixed read calls at most. Tool names and scopes never come from model output.
    application = await call_tool("get_application", base, delegation)
    await call_tool("get_validation_results", base, delegation)
    policy = await call_tool("search_policy", {**base, "query": data.question, "filters": {}}, delegation)
    documents = await call_tool("search_application_documents", {**base, "query": data.question}, delegation)
    evidence = [*policy["sources"], *documents["sources"]]
    mode = "hybrid" if "hybrid" in (policy["retrieval_mode"], documents["retrieval_mode"]) else "keyword"
    result = answer_from_sources(data.question, application["source"], evidence, mode)
    result["tools_used"] = ["get_application", "get_validation_results", "search_policy", "search_application_documents"]
    return result

"""Permission-first PostgreSQL full-text and optional vector retrieval."""

import re
from dataclasses import dataclass

from fastapi import HTTPException
from openai import OpenAIError
from sqlalchemy import and_, exists, func, select
from sqlalchemy.orm import Session

from app.models import (
    ChunkEmbedding,
    DocumentVersion,
    EvidenceChunk,
    PolicyDocument,
    User,
)
from app.providers import EmbeddingProvider, embedding_provider
from app.workflow import scoped_application

STOPWORDS = {"a", "an", "and", "are", "can", "do", "does", "for", "from", "how", "i", "in", "is", "it", "of", "on", "or", "our", "the", "this", "to", "what", "when", "which", "who", "why", "with"}
RRF_K = 60


@dataclass(frozen=True)
class SearchResult:
    sources: list[dict]
    retrieval_mode: str
    semantic_available: bool
    semantic_note: str | None


def keywords(query: str) -> list[str]:
    return [word for word in dict.fromkeys(re.findall(r"[a-z0-9]+", query.casefold())) if len(word) > 2 and word not in STOPWORDS][:12]


def allowed_chunks(db: Session, actor: User, *, application_id: str | None, scope: str, policy_slug: str | None, document_type: str | None, include_history: bool):
    if scope not in {"all", "policy", "documents"}:
        raise HTTPException(status_code=422, detail="Invalid search scope")
    if scope == "documents" and not application_id:
        raise HTTPException(status_code=422, detail="An application is required for document search")
    if application_id:
        scoped_application(db, application_id, actor)
    policy = and_(EvidenceChunk.source_kind == "policy", EvidenceChunk.policy_id == PolicyDocument.id, PolicyDocument.current.is_(True))
    if policy_slug:
        policy = and_(policy, PolicyDocument.slug == policy_slug)
    # The correlated alias below keeps superseded versions out of default search.
    newer = DocumentVersion.__table__.alias("newer")
    document = and_(EvidenceChunk.source_kind == "document", EvidenceChunk.document_id == DocumentVersion.id,
                    EvidenceChunk.application_id == application_id, DocumentVersion.status == "completed")
    if document_type:
        if document_type not in {"company_details", "invoice"}:
            raise HTTPException(status_code=422, detail="Invalid document type")
        document = and_(document, DocumentVersion.document_type == document_type)
    if not include_history:
        document = and_(document, ~exists(select(newer.c.id).where(
            newer.c.application_id == DocumentVersion.application_id,
            newer.c.document_type == DocumentVersion.document_type,
            newer.c.version > DocumentVersion.version,
        )))
    if scope == "policy":
        criterion = policy
    elif scope == "documents":
        criterion = document
    else:
        from sqlalchemy import or_
        criterion = or_(policy, document) if application_id else policy
    return criterion


def source_payload(chunk: EvidenceChunk, *, score: float | None = None) -> dict:
    return {
        "id": chunk.id, "source_id": chunk.source_id, "source_kind": chunk.source_kind,
        "title": chunk.title, "heading": chunk.heading, "version": chunk.version,
        "page_number": chunk.page_number, "application_id": chunk.application_id,
        "document_id": chunk.document_id, "excerpt": chunk.content[:600],
        "score": round(score, 6) if score is not None else None,
    }


def search_evidence(
    db: Session, actor: User, query: str, *, application_id: str | None = None,
    scope: str = "all", policy_slug: str | None = None, document_type: str | None = None,
    include_history: bool = False, limit: int = 8,
    provider: EmbeddingProvider | None = None,
) -> SearchResult:
    query = query.strip()[:500]
    if not query:
        raise HTTPException(status_code=422, detail="Enter a search question")
    limit = max(1, min(limit, 20))
    criterion = allowed_chunks(db, actor, application_id=application_id, scope=scope,
                               policy_slug=policy_slug, document_type=document_type, include_history=include_history)
    terms = keywords(query)
    if not terms:
        return SearchResult([], "keyword", False, "No searchable terms")
    base = select(EvidenceChunk).outerjoin(PolicyDocument, EvidenceChunk.policy_id == PolicyDocument.id).outerjoin(DocumentVersion, EvidenceChunk.document_id == DocumentVersion.id).where(criterion)
    if db.bind.dialect.name == "postgresql":
        search_vector = func.to_tsvector("english", EvidenceChunk.content)
        search_query = func.websearch_to_tsquery("english", " OR ".join(terms))
        rank = func.ts_rank_cd(search_vector, search_query)
        lexical = db.scalars(base.where(search_vector.op("@@")(search_query)).order_by(rank.desc(), EvidenceChunk.source_id).limit(limit * 4)).all()
    else:
        rows = db.scalars(base).all()
        lexical = sorted((row for row in rows if any(term in (row.content + " " + row.title + " " + row.heading).casefold() for term in terms)),
                         key=lambda row: (-sum((row.content + " " + row.title + " " + row.heading).casefold().count(term) for term in terms), row.source_id))[:limit * 4]

    provider = provider if provider is not None else embedding_provider()
    semantic: list[EvidenceChunk] = []
    semantic_note = None
    if provider is not None and db.bind.dialect.name == "postgresql":
        try:
            vector = provider.embed(query)
            distance = ChunkEmbedding.embedding.cosine_distance(vector)
            semantic = db.scalars(base.join(ChunkEmbedding, ChunkEmbedding.chunk_id == EvidenceChunk.id).where(
                ChunkEmbedding.provider == provider.name, ChunkEmbedding.model == provider.model,
                ChunkEmbedding.dimensions == len(vector), distance <= 0.65,
            ).order_by(distance, EvidenceChunk.source_id).limit(limit * 4)).all()
            if not semantic:
                semantic_note = "No matching indexed embeddings; keyword search remains available"
        except (OpenAIError, OSError, ValueError):
            semantic_note = "Semantic search could not be reached; keyword results are shown"
    elif provider is None:
        semantic_note = "Semantic search requires provider credentials"
    else:
        semantic_note = "Semantic search requires PostgreSQL"

    fused: dict[str, tuple[EvidenceChunk, float]] = {}
    for ranking in (lexical, semantic):
        for position, chunk in enumerate(ranking, start=1):
            previous = fused.get(chunk.id, (chunk, 0.0))[1]
            fused[chunk.id] = (chunk, previous + 1.0 / (RRF_K + position))
    ordered = sorted(fused.values(), key=lambda pair: (-pair[1], pair[0].source_id))[:limit]
    return SearchResult([source_payload(chunk, score=score) for chunk, score in ordered],
                        "hybrid" if semantic else "keyword", bool(semantic), semantic_note)


def get_source(db: Session, actor: User, source_id: str) -> dict:
    chunk = db.scalar(select(EvidenceChunk).where(EvidenceChunk.source_id == source_id))
    if chunk is None:
        raise HTTPException(status_code=404, detail="Source not found")
    if chunk.application_id:
        scoped_application(db, chunk.application_id, actor)
    elif chunk.policy_id:
        policy = db.get(PolicyDocument, chunk.policy_id)
        if policy is None:
            raise HTTPException(status_code=404, detail="Source not found")
    return {**source_payload(chunk), "content": chunk.content}

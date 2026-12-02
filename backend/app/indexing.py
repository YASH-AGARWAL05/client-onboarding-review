"""Idempotent indexing for immutable policies and document versions."""

from openai import OpenAIError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.chunking import make_chunks
from app.models import ChunkEmbedding, DocumentVersion, EvidenceChunk, PolicyDocument
from app.providers import EmbeddingProvider


def maybe_embed(db: Session, chunk: EvidenceChunk, provider: EmbeddingProvider | None) -> None:
    if provider is None:
        return
    existing = db.scalar(select(ChunkEmbedding).where(
        ChunkEmbedding.chunk_id == chunk.id,
        ChunkEmbedding.provider == provider.name,
        ChunkEmbedding.model == provider.model,
    ))
    if existing and existing.content_sha256 == chunk.content_sha256:
        return
    if existing:
        db.delete(existing)
        db.flush()
    reusable = db.scalar(select(ChunkEmbedding).where(
        ChunkEmbedding.content_sha256 == chunk.content_sha256,
        ChunkEmbedding.provider == provider.name,
        ChunkEmbedding.model == provider.model,
    ).limit(1))
    vector = reusable.embedding if reusable else provider.embed(chunk.content)
    if len(vector) != 1536:
        raise ValueError("Embedding dimensions must be 1536")
    db.add(ChunkEmbedding(chunk_id=chunk.id, provider=provider.name, model=provider.model,
                          dimensions=len(vector), content_sha256=chunk.content_sha256, embedding=vector))


def index_policy(db: Session, policy: PolicyDocument, provider: EmbeddingProvider | None = None) -> None:
    for item in make_chunks([(None, policy.content)], policy.title):
        source_id = f"policy:{policy.slug}:v{policy.version}:c{item.index}"
        chunk = db.scalar(select(EvidenceChunk).where(EvidenceChunk.source_id == source_id))
        if chunk is None:
            chunk = EvidenceChunk(source_id=source_id, source_kind="policy", policy_id=policy.id,
                                  title=policy.title, heading=item.heading, version=policy.version,
                                  chunk_index=item.index, content=item.content, content_sha256=item.content_sha256)
            db.add(chunk)
            db.flush()
        elif chunk.content_sha256 != item.content_sha256:
            raise ValueError("A policy version changed without a version increment")
        maybe_embed(db, chunk, provider)


def index_document(db: Session, document: DocumentVersion, pages: list[tuple[int | None, str]], provider: EmbeddingProvider | None = None) -> None:
    for item in make_chunks(pages, document.document_type.replace("_", " ").capitalize()):
        source_id = f"document:{document.id}:v{document.version}:p{item.page_number or 0}:c{item.index}"
        chunk = db.scalar(select(EvidenceChunk).where(EvidenceChunk.source_id == source_id))
        if chunk is None:
            chunk = EvidenceChunk(source_id=source_id, source_kind="document", document_id=document.id,
                                  application_id=document.application_id, title=document.original_filename,
                                  heading=item.heading, version=document.version, page_number=item.page_number,
                                  chunk_index=item.index, content=item.content, content_sha256=item.content_sha256)
            db.add(chunk)
            db.flush()
        elif chunk.content_sha256 != item.content_sha256:
            raise ValueError("An immutable document version changed")
        maybe_embed(db, chunk, provider)


def remove_document_chunks(db: Session, document_id: str) -> None:
    ids = db.scalars(select(EvidenceChunk.id).where(EvidenceChunk.document_id == document_id)).all()
    if ids:
        db.execute(delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(ids)))
        db.execute(delete(EvidenceChunk).where(EvidenceChunk.id.in_(ids)))


def index_document_resilient(db: Session, document: DocumentVersion, pages: list[tuple[int | None, str]], provider: EmbeddingProvider | None) -> bool:
    if provider is None:
        index_document(db, document, pages)
        return False
    try:
        with db.begin_nested():
            index_document(db, document, pages, provider)
    except (OpenAIError, OSError, ValueError):
        index_document(db, document, pages)
        return False
    return True


def index_policy_resilient(db: Session, policy: PolicyDocument, provider: EmbeddingProvider | None) -> bool:
    if provider is None:
        index_policy(db, policy)
        return False
    try:
        with db.begin_nested():
            index_policy(db, policy, provider)
    except (OpenAIError, OSError, ValueError):
        index_policy(db, policy)
        return False
    return True

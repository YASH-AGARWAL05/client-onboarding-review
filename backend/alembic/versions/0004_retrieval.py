"""Versioned policies, scoped chunks and optional real embeddings."""

import sqlalchemy as sa
from pgvector.sqlalchemy import VECTOR

from alembic import op

revision = "0004_retrieval"
down_revision = "0003_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "policy_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("current", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("slug", "version", name="uq_policy_slug_version"),
    )
    op.create_index("ix_policy_current", "policy_documents", ["slug", "current"])
    op.create_table(
        "evidence_chunks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_id", sa.String(180), nullable=False),
        sa.Column("source_kind", sa.String(20), nullable=False),
        sa.Column("policy_id", sa.String(36), sa.ForeignKey("policy_documents.id"), nullable=True),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("document_versions.id"), nullable=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("heading", sa.String(160), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", name="uq_evidence_source_id"),
        sa.CheckConstraint("(source_kind = 'policy' AND policy_id IS NOT NULL AND document_id IS NULL AND application_id IS NULL) OR (source_kind = 'document' AND policy_id IS NULL AND document_id IS NOT NULL AND application_id IS NOT NULL)", name="ck_evidence_scope"),
    )
    op.create_index("ix_evidence_application", "evidence_chunks", ["application_id", "document_id"])
    op.create_index("ix_evidence_policy", "evidence_chunks", ["policy_id"])
    op.execute("CREATE INDEX ix_evidence_chunks_fts ON evidence_chunks USING gin (to_tsvector('english', content))")
    op.create_table(
        "chunk_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("chunk_id", sa.String(36), sa.ForeignKey("evidence_chunks.id"), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("embedding", VECTOR(1536), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("chunk_id", "provider", "model", name="uq_chunk_embedding_config"),
    )
    op.create_index("ix_chunk_embeddings_chunk_id", "chunk_embeddings", ["chunk_id"])
    op.execute("CREATE INDEX ix_chunk_embeddings_vector ON chunk_embeddings USING hnsw (embedding vector_cosine_ops)")


def downgrade() -> None:
    op.drop_index("ix_chunk_embeddings_vector", table_name="chunk_embeddings")
    op.drop_index("ix_chunk_embeddings_chunk_id", table_name="chunk_embeddings")
    op.drop_table("chunk_embeddings")
    op.drop_index("ix_evidence_chunks_fts", table_name="evidence_chunks")
    op.drop_index("ix_evidence_policy", table_name="evidence_chunks")
    op.drop_index("ix_evidence_application", table_name="evidence_chunks")
    op.drop_table("evidence_chunks")
    op.drop_index("ix_policy_current", table_name="policy_documents")
    op.drop_table("policy_documents")

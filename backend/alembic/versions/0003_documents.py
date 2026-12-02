"""Store private document versions, extracted evidence and review findings."""

import sqlalchemy as sa

from alembic import op

revision = "0003_documents"
down_revision = "0002_core_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("document_type", sa.String(40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(120), nullable=False, unique=True),
        sa.Column("media_type", sa.String(80), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error_message", sa.String(300), nullable=True),
        sa.Column("processing_attempts", sa.Integer(), nullable=False),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("application_id", "document_type", "version", name="uq_document_type_version"),
        sa.CheckConstraint("document_type IN ('company_details', 'invoice')", name="ck_document_type"),
        sa.CheckConstraint("status IN ('queued', 'processing', 'completed', 'failed')", name="ck_document_status"),
    )
    op.create_index("ix_document_versions_application_id", "document_versions", ["application_id"])
    op.create_table(
        "extracted_fields",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("document_versions.id"), nullable=False),
        sa.Column("field_name", sa.String(50), nullable=False),
        sa.Column("value", sa.String(500), nullable=False),
        sa.Column("extraction_mode", sa.String(30), nullable=False),
        sa.Column("source_excerpt", sa.String(600), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extracted_fields_document_id", "extracted_fields", ["document_id"])
    op.create_table(
        "validation_flags",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("code", sa.String(60), nullable=False),
        sa.Column("message", sa.String(300), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("source_document_id", sa.String(36), sa.ForeignKey("document_versions.id"), nullable=True),
        sa.Column("comparison_document_id", sa.String(36), sa.ForeignKey("document_versions.id"), nullable=True),
        sa.Column("resolution_reason", sa.Text(), nullable=True),
        sa.Column("resolved_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_validation_flags_application_id", "validation_flags", ["application_id"])
    op.create_table(
        "reviewer_corrections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("document_versions.id"), nullable=True),
        sa.Column("field_name", sa.String(50), nullable=False),
        sa.Column("corrected_value", sa.String(500), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_reviewer_corrections_application_id", "reviewer_corrections", ["application_id"])


def downgrade() -> None:
    op.drop_index("ix_reviewer_corrections_application_id", table_name="reviewer_corrections")
    op.drop_table("reviewer_corrections")
    op.drop_index("ix_validation_flags_application_id", table_name="validation_flags")
    op.drop_table("validation_flags")
    op.drop_index("ix_extracted_fields_document_id", table_name="extracted_fields")
    op.drop_table("extracted_fields")
    op.drop_index("ix_document_versions_application_id", table_name="document_versions")
    op.drop_table("document_versions")

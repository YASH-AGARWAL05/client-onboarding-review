"""Reviewer approved MCP actions."""

import sqlalchemy as sa

from alembic import op

revision = "0005_mcp_actions"
down_revision = "0004_retrieval"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "proposed_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False),
        sa.Column("expected_version", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("actor_id", "idempotency_key", name="uq_proposed_action_idempotency"),
    )
    op.create_index("ix_proposed_actions_application_id", "proposed_actions", ["application_id"])
    op.create_index("ix_proposed_actions_actor_id", "proposed_actions", ["actor_id"])
    op.create_table(
        "review_tasks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("actor_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_review_tasks_application_id", "review_tasks", ["application_id"])


def downgrade() -> None:
    op.drop_table("review_tasks")
    op.drop_table("proposed_actions")

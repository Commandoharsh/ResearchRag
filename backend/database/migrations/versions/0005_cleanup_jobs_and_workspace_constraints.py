"""Add document cleanup outbox and workspace reference constraints.

Revision ID: 0005_cleanup_workspace
Revises: 0004_workspaces
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


revision = "0005_cleanup_workspace"
down_revision = "0004_workspaces"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "document_cleanup_jobs" not in inspector.get_table_names():
        op.create_table(
            "document_cleanup_jobs",
            sa.Column("id", sa.Text(), primary_key=True),
            sa.Column("document_id", sa.Text(), nullable=False),
            sa.Column("file_path", sa.Text(), nullable=False),
            sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
            sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.Text(), nullable=False),
            sa.Column("updated_at", sa.Text(), nullable=False),
        )
        op.create_index(
            "ix_document_cleanup_jobs_document_id",
            "document_cleanup_jobs",
            ["document_id"],
        )

    if bind.dialect.name == "postgresql":
        bind.execute(sa.text(
            "ALTER TABLE documents ADD CONSTRAINT fk_documents_workspace "
            "FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE RESTRICT"
        ))
        bind.execute(sa.text(
            "ALTER TABLE conversations ADD CONSTRAINT fk_conversations_workspace "
            "FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE RESTRICT"
        ))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text(
            "ALTER TABLE documents DROP CONSTRAINT IF EXISTS fk_documents_workspace"
        ))
        bind.execute(sa.text(
            "ALTER TABLE conversations DROP CONSTRAINT IF EXISTS fk_conversations_workspace"
        ))
    inspector = sa.inspect(bind)
    if "document_cleanup_jobs" in inspector.get_table_names():
        op.drop_index("ix_document_cleanup_jobs_document_id", table_name="document_cleanup_jobs")
        op.drop_table("document_cleanup_jobs")

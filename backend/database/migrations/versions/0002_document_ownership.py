"""Add per-user ownership to uploaded documents.

Revision ID: 0002_document_ownership
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_document_ownership"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("user_id", sa.Text(), nullable=True))
    op.create_index("ix_documents_user_id", "documents", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_documents_user_id", table_name="documents")
    op.drop_column("documents", "user_id")

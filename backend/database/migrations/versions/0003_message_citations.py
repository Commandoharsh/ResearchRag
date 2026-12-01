"""Persist citation evidence with assistant messages.

Revision ID: 0003_message_citations
Revises: 0002_document_ownership
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_message_citations"
down_revision = "0002_document_ownership"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("citations", sa.Text(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("messages", "citations")

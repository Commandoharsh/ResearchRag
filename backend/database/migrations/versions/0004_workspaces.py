"""Add user workspaces and scope documents/conversations to them.

Revision ID: 0004_workspaces
Revises: 0003_message_citations
"""
from datetime import datetime, timezone
from uuid import uuid4

from alembic import op
import sqlalchemy as sa

revision = "0004_workspaces"
down_revision = "0003_message_citations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )
    op.create_index("ix_workspaces_user_id", "workspaces", ["user_id"])
    op.add_column("documents", sa.Column("workspace_id", sa.Text(), nullable=True))
    op.add_column("conversations", sa.Column("workspace_id", sa.Text(), nullable=True))
    op.create_index("ix_documents_workspace_id", "documents", ["workspace_id"])
    op.create_index("ix_conversations_workspace_id", "conversations", ["workspace_id"])

    bind = op.get_bind()
    users = bind.execute(sa.text("SELECT id FROM users")).fetchall()
    now = datetime.now(timezone.utc).isoformat()
    for user in users:
        user_id = user[0]
        workspace_id = str(uuid4())
        bind.execute(
            sa.text("INSERT INTO workspaces (id, user_id, name, created_at, updated_at) "
                    "VALUES (:id, :user_id, :name, :created_at, :updated_at)"),
            {"id": workspace_id, "user_id": user_id, "name": "My Workspace",
             "created_at": now, "updated_at": now},
        )
        bind.execute(
            sa.text("UPDATE documents SET workspace_id = :workspace_id "
                    "WHERE user_id = :user_id AND workspace_id IS NULL"),
            {"workspace_id": workspace_id, "user_id": user_id},
        )
        bind.execute(
            sa.text("UPDATE conversations SET workspace_id = :workspace_id "
                    "WHERE user_id = :user_id AND workspace_id IS NULL"),
            {"workspace_id": workspace_id, "user_id": user_id},
        )


def downgrade() -> None:
    op.drop_index("ix_conversations_workspace_id", table_name="conversations")
    op.drop_index("ix_documents_workspace_id", table_name="documents")
    op.drop_column("conversations", "workspace_id")
    op.drop_column("documents", "workspace_id")
    op.drop_index("ix_workspaces_user_id", table_name="workspaces")
    op.drop_table("workspaces")

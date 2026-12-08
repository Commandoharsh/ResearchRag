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
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "workspaces" not in tables:
        op.create_table(
            "workspaces",
            sa.Column("id", sa.Text(), primary_key=True),
            sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("created_at", sa.Text(), nullable=False),
            sa.Column("updated_at", sa.Text(), nullable=False),
        )
    for table in ("documents", "conversations"):
        columns = {column["name"] for column in sa.inspect(bind).get_columns(table)}
        if "workspace_id" not in columns:
            op.add_column(table, sa.Column("workspace_id", sa.Text(), nullable=True))
    for table, index in (("workspaces", "ix_workspaces_user_id"),
                         ("documents", "ix_documents_workspace_id"),
                         ("conversations", "ix_conversations_workspace_id")):
        indexes = {item["name"] for item in sa.inspect(bind).get_indexes(table)}
        if index not in indexes:
            op.create_index(index, table, ["user_id" if table == "workspaces" else "workspace_id"])

    now = datetime.now(timezone.utc).isoformat()
    users = bind.execute(sa.text("SELECT id FROM users")).fetchall()
    for user in users:
        user_id = user[0]
        existing = bind.execute(
            sa.text("SELECT id FROM workspaces WHERE user_id = :user_id ORDER BY created_at LIMIT 1"),
            {"user_id": user_id},
        ).first()
        workspace_id = existing[0] if existing else str(uuid4())
        if existing is None:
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
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, index in (("conversations", "ix_conversations_workspace_id"),
                         ("documents", "ix_documents_workspace_id"),
                         ("workspaces", "ix_workspaces_user_id")):
        if table in inspector.get_table_names() and index in {x["name"] for x in inspector.get_indexes(table)}:
            op.drop_index(index, table_name=table)
    for table in ("conversations", "documents"):
        if "workspace_id" in {x["name"] for x in sa.inspect(bind).get_columns(table)}:
            op.drop_column(table, "workspace_id")
    if "workspaces" in sa.inspect(bind).get_table_names():
        op.drop_table("workspaces")

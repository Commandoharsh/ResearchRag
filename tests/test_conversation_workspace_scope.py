from backend.database.conversation_repository import ConversationRepository
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository
from datetime import datetime, timezone


def test_conversations_are_isolated_by_workspace(tmp_path):
    database = Database(str(tmp_path / "conversation-workspaces.db"))
    now = datetime.now(timezone.utc).isoformat()
    with database._connect() as connection:
        connection.execute(
            "INSERT INTO users (id, email, password_hash, is_active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("member", "member@example.test", "hash", 1, now, now),
        )
        connection.commit()

    workspaces = WorkspaceRepository(database)
    research = workspaces.ensure_default("member")
    projects = workspaces.create("member", "Projects")
    conversations = ConversationRepository(database)
    research_chat = conversations.create("member", "Research discussion", research["id"])
    project_chat = conversations.create("member", "Project discussion", projects["id"])

    assert [item.id for item in conversations.list_for_user("member", research["id"])] == [research_chat.id]
    assert [item.id for item in conversations.list_for_user("member", projects["id"])] == [project_chat.id]
    assert conversations.get_for_user(research_chat.id, "member", projects["id"]) is None
    assert conversations.delete_for_user(research_chat.id, "member", projects["id"]) is False

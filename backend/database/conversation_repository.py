import json
from datetime import datetime, timezone
from uuid import uuid4

from backend.database.conversation_models import ConversationRecord
from backend.database.message_models import MessageRecord


class ConversationRepository:
    def __init__(self, database):
        self.database = database

    def create(self, user_id, title, workspace_id=None):
        now = datetime.now(timezone.utc)
        item = ConversationRecord(
            id=str(uuid4()), user_id=user_id, title=title.strip() or "New Conversation",
            created_at=now, updated_at=now, workspace_id=workspace_id,
        )
        with self.database._connect() as connection:
            if not self.database.is_postgres:
                connection.execute("BEGIN IMMEDIATE")
            if workspace_id is not None:
                row = connection.execute(
                    ("SELECT id FROM workspaces WHERE id = ? AND user_id = ?" +
                     (" FOR UPDATE" if self.database.is_postgres else "")),
                    (workspace_id, user_id),
                ).fetchone()
                if row is None:
                    raise ValueError("Invalid workspace for conversation.")
            connection.execute(
                "INSERT INTO conversations (id, user_id, title, created_at, updated_at, workspace_id) VALUES (?, ?, ?, ?, ?, ?)",
                (item.id, item.user_id, item.title, item.created_at.isoformat(),
                 item.updated_at.isoformat(), item.workspace_id),
            )
            connection.commit()
        return item

    def get(self, conversation_id):
        with self.database._connect() as connection:
            row = connection.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        return self._conversation_from_row(row) if row else None

    def get_for_user(self, conversation_id, user_id, workspace_id=None):
        sql = "SELECT * FROM conversations WHERE id = ? AND user_id = ?"
        params = [conversation_id, user_id]
        if workspace_id is not None:
            sql += " AND workspace_id = ?"
            params.append(workspace_id)
        with self.database._connect() as connection:
            row = connection.execute(sql, tuple(params)).fetchone()
        return self._conversation_from_row(row) if row else None

    def list_for_user(self, user_id, workspace_id=None):
        sql = "SELECT * FROM conversations WHERE user_id = ?"
        params = [user_id]
        if workspace_id is not None:
            sql += " AND workspace_id = ?"
            params.append(workspace_id)
        sql += " ORDER BY updated_at DESC"
        with self.database._connect() as connection:
            rows = connection.execute(sql, tuple(params)).fetchall()
        return [self._conversation_from_row(row) for row in rows]

    def delete_for_user(self, conversation_id, user_id, workspace_id=None):
        with self.database._connect() as connection:
            sql = "SELECT id FROM conversations WHERE id = ? AND user_id = ?"
            params = [conversation_id, user_id]
            if workspace_id is not None:
                sql += " AND workspace_id = ?"
                params.append(workspace_id)
            row = connection.execute(sql, tuple(params)).fetchone()
            if row is None:
                return False
            connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            connection.execute("DELETE FROM conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))
            connection.commit()
        return True

    def touch(self, conversation_id):
        with self.database._connect() as connection:
            connection.execute("UPDATE conversations SET updated_at = ? WHERE id = ?",
                               (datetime.now(timezone.utc).isoformat(), conversation_id))
            connection.commit()

    def add_message(self, conversation_id, role, content, citations=None):
        if role not in {"user", "assistant", "system"}:
            raise ValueError(f"Invalid message role: {role}")
        if not content.strip():
            raise ValueError("Message content cannot be empty.")
        message = MessageRecord(
            id=str(uuid4()), conversation_id=conversation_id, role=role, content=content,
            created_at=datetime.now(timezone.utc), citations=citations or [],
        )
        with self.database._connect() as connection:
            connection.execute(
                "INSERT INTO messages (id, conversation_id, role, content, created_at, citations) VALUES (?, ?, ?, ?, ?, ?)",
                (message.id, message.conversation_id, message.role, message.content,
                 message.created_at.isoformat(), json.dumps(message.citations, ensure_ascii=False)),
            )
            connection.commit()
        self.touch(conversation_id)
        return message

    def get_messages(self, conversation_id):
        with self.database._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC", (conversation_id,)
            ).fetchall()
        return [self._message_from_row(row) for row in rows]

    def get_recent_messages(self, conversation_id, limit=10):
        if limit <= 0:
            return []
        with self.database._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at DESC LIMIT ?",
                (conversation_id, limit),
            ).fetchall()
        items = [self._message_from_row(row) for row in rows]
        items.reverse()
        return items

    @staticmethod
    def _conversation_from_row(row):
        keys = row.keys()
        return ConversationRecord(
            id=row["id"], user_id=row["user_id"], title=row["title"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            workspace_id=row["workspace_id"] if "workspace_id" in keys else None,
        )

    @staticmethod
    def _message_from_row(row):
        try:
            citations = json.loads(row["citations"] or "[]") if "citations" in row.keys() else []
        except (TypeError, json.JSONDecodeError):
            citations = []
        return MessageRecord(
            id=row["id"], conversation_id=row["conversation_id"], role=row["role"],
            content=row["content"], created_at=datetime.fromisoformat(row["created_at"]),
            citations=citations if isinstance(citations, list) else [],
        )

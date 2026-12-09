from datetime import datetime, timezone
from uuid import uuid4


class WorkspaceRepository:
    def __init__(self, database):
        self.database = database

    def ensure_default(self, user_id: str):
        items = self.list_for_user(user_id)
        if items:
            return items[0]
        return self.create(user_id, "My Workspace")

    def create(self, user_id: str, name: str):
        clean = name.strip()
        if not clean:
            raise ValueError("Workspace name cannot be empty.")
        now = datetime.now(timezone.utc).isoformat()
        item = {"id": str(uuid4()), "user_id": user_id, "name": clean,
                "created_at": now, "updated_at": now}
        with self.database._connect() as connection:
            connection.execute(
                "INSERT INTO workspaces (id, user_id, name, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (item["id"], user_id, clean, now, now),
            )
            connection.commit()
        return item

    def list_for_user(self, user_id: str):
        with self.database._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM workspaces WHERE user_id = ? ORDER BY created_at ASC",
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_for_user(self, workspace_id: str, user_id: str):
        with self.database._connect() as connection:
            row = connection.execute(
                "SELECT * FROM workspaces WHERE id = ? AND user_id = ?",
                (workspace_id, user_id),
            ).fetchone()
        return dict(row) if row is not None else None

    def rename(self, workspace_id: str, user_id: str, name: str):
        clean = name.strip()
        if not clean:
            raise ValueError("Workspace name cannot be empty.")
        with self.database._connect() as connection:
            cursor = connection.execute(
                "UPDATE workspaces SET name = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (clean, datetime.now(timezone.utc).isoformat(), workspace_id, user_id),
            )
            connection.commit()
        return self.get_for_user(workspace_id, user_id) if cursor.rowcount else None

    def delete_empty(self, workspace_id: str, user_id: str):
        with self.database._connect() as connection:
            if not self.database.is_postgres:
                connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                ("SELECT id FROM workspaces WHERE id = ? AND user_id = ?" +
                 (" FOR UPDATE" if self.database.is_postgres else "")),
                (workspace_id, user_id),
            ).fetchone()
            if row is None:
                return False
            counts = connection.execute(
                "SELECT (SELECT COUNT(*) FROM documents WHERE workspace_id = ?) + "
                "(SELECT COUNT(*) FROM conversations WHERE workspace_id = ?) AS total",
                (workspace_id, workspace_id),
            ).fetchone()
            if counts["total"]:
                raise ValueError("Move or delete this workspace's documents and conversations before deleting it.")
            connection.execute("DELETE FROM workspaces WHERE id = ? AND user_id = ?", (workspace_id, user_id))
            connection.commit()
        return True

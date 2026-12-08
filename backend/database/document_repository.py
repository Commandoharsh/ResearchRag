from datetime import datetime, timezone

from backend.database.models import DocumentRecord


class DocumentRepository:
    def __init__(self, database):
        self.database = database

    def create(self, document):
        with self.database._connect() as connection:
            connection.execute("""
                INSERT INTO documents (
                    id, filename, file_path, file_type, file_size, status, chunk_count,
                    created_at, updated_at, error_message, user_id, workspace_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                document.id, document.filename, document.file_path, document.file_type,
                document.file_size, document.status, document.chunk_count,
                document.created_at.isoformat(), document.updated_at.isoformat(),
                document.error_message, document.user_id, document.workspace_id,
            ))
            connection.commit()
        return document

    def get(self, document_id):
        with self.database._connect() as connection:
            row = connection.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
        return self._row_to_document(row) if row else None

    def get_for_user(self, document_id, user_id, workspace_id=None):
        sql = "SELECT * FROM documents WHERE id = ? AND user_id = ?"
        params = [document_id, user_id]
        if workspace_id is not None:
            sql += " AND workspace_id = ?"
            params.append(workspace_id)
        with self.database._connect() as connection:
            row = connection.execute(sql, tuple(params)).fetchone()
        return self._row_to_document(row) if row else None

    def list_for_user(self, user_id, workspace_id=None):
        sql = "SELECT * FROM documents WHERE user_id = ?"
        params = [user_id]
        if workspace_id is not None:
            sql += " AND workspace_id = ?"
            params.append(workspace_id)
        sql += " ORDER BY created_at DESC"
        with self.database._connect() as connection:
            rows = connection.execute(sql, tuple(params)).fetchall()
        return [self._row_to_document(row) for row in rows]

    def update_status(self, document_id, status, chunk_count=None, error_message=None):
        updated_at = datetime.now(timezone.utc).isoformat()
        with self.database._connect() as connection:
            if chunk_count is None:
                connection.execute(
                    "UPDATE documents SET status = ?, updated_at = ?, error_message = ? WHERE id = ?",
                    (status, updated_at, error_message, document_id),
                )
            else:
                connection.execute(
                    "UPDATE documents SET status = ?, chunk_count = ?, updated_at = ?, error_message = ? WHERE id = ?",
                    (status, chunk_count, updated_at, error_message, document_id),
                )
            connection.commit()

    def delete(self, document_id):
        with self.database._connect() as connection:
            connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            connection.commit()

    def delete_for_user(self, document_id, user_id):
        with self.database._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM documents WHERE id = ? AND user_id = ?", (document_id, user_id)
            )
            connection.commit()
            return cursor.rowcount > 0

    @staticmethod
    def _row_to_document(row):
        keys = row.keys()
        return DocumentRecord(
            id=row["id"], filename=row["filename"], file_path=row["file_path"],
            file_type=row["file_type"], file_size=row["file_size"], status=row["status"],
            chunk_count=row["chunk_count"], created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]), error_message=row["error_message"],
            user_id=row["user_id"] if "user_id" in keys else None,
            workspace_id=row["workspace_id"] if "workspace_id" in keys else None,
        )

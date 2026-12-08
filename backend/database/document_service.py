from datetime import datetime, timezone
from uuid import uuid4

from backend.database.models import DocumentRecord


class DocumentService:
    def __init__(self, repository):
        self.repository = repository

    def register(self, filename, file_path, file_size, file_type="pdf", user_id=None, workspace_id=None):
        now = datetime.now(timezone.utc)
        document = DocumentRecord(
            id=str(uuid4()), filename=filename, file_path=file_path, file_type=file_type,
            file_size=file_size, status="uploaded", chunk_count=0,
            created_at=now, updated_at=now, user_id=user_id, workspace_id=workspace_id,
        )
        return self.repository.create(document)

    def mark_indexing(self, document_id):
        self.repository.update_status(document_id, status="indexing")

    def mark_indexed(self, document_id, chunk_count):
        self.repository.update_status(document_id, status="indexed", chunk_count=chunk_count)

    def mark_failed(self, document_id, error_message):
        self.repository.update_status(document_id, status="failed", error_message=error_message)

    def get(self, document_id):
        return self.repository.get(document_id)

    def list_documents(self):
        return self.repository.list()

    def list_for_user(self, user_id, workspace_id=None):
        return self.repository.list_for_user(user_id, workspace_id)

    def get_for_user(self, document_id, user_id, workspace_id=None):
        return self.repository.get_for_user(document_id, user_id, workspace_id)

    def delete(self, document_id):
        self.repository.delete(document_id)

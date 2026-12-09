"""Background tasks for multi-format document ingestion."""
import tempfile
from pathlib import Path
from datetime import datetime, timezone

from backend.rag.application import create_rag_application
from backend.storage.document_storage import get_document_storage
from backend.worker.celery_app import celery_app
from backend.database.database import Database


def next_job_file_path(document_id: str) -> str:
    with Database()._connect() as connection:
        row = connection.execute(
            "SELECT file_path FROM document_cleanup_jobs WHERE document_id = ? AND status != 'complete' ORDER BY created_at LIMIT 1",
            (document_id,),
        ).fetchone()
    if row is None:
        raise LookupError("Document cleanup job not found.")
    return row["file_path"]


def mark_cleanup_failed(document_id: str, error_message: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with Database()._connect() as connection:
        connection.execute(
            "UPDATE document_cleanup_jobs SET status = 'failed', attempt_count = attempt_count + 1, error_message = ?, updated_at = ? WHERE document_id = ?",
            (error_message, now, document_id),
        )
        connection.commit()


def mark_cleanup_complete(document_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with Database()._connect() as connection:
        connection.execute(
            "UPDATE document_cleanup_jobs SET status = 'complete', error_message = NULL, updated_at = ? WHERE document_id = ?",
            (now, document_id),
        )
        connection.commit()


@celery_app.task(bind=True, name="researchrag.index_document", max_retries=3, default_retry_delay=15)
def index_document(self, document_id: str, storage_key: str):
    application = None
    temp_path = None
    try:
        application = create_rag_application()
        document = application.get_document(document_id)
        if document is None:
            return {"document_id": document_id, "status": "deleted"}
        suffix = Path(document.filename).suffix.lower() or ".bin"
        with tempfile.NamedTemporaryFile(prefix="researchrag-worker-", suffix=suffix, delete=False) as tmp:
            temp_path = Path(tmp.name)
        get_document_storage().download_file(storage_key, temp_path)
        result = application.index_registered_file(document_id, str(temp_path))
        return {"document_id": document_id, "status": "indexed", "chunks": result["chunks"]}
    except Exception as exc:
        if application is not None and application.get_document(document_id) is None:
            return {"document_id": document_id, "status": "deleted"}
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        if application is not None and application.get_document(document_id) is not None:
            application.document_service.mark_failed(document_id, str(exc))
        raise
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@celery_app.task(bind=True, name="researchrag.cleanup_document", max_retries=5, default_retry_delay=30)
def cleanup_document(self, document_id: str):
    application = None
    try:
        application = create_rag_application()
        application.state.vector_store.delete_by_document_id(document_id)
        get_document_storage().delete_file(
            next_job_file_path(document_id)
        )
        mark_cleanup_complete(document_id)
        application.state.refresh_bm25_if_changed()
        return {"document_id": document_id, "status": "cleaned"}
    except Exception as exc:
        mark_cleanup_failed(document_id, str(exc))
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        raise


@celery_app.task(name="researchrag.cleanup_document_outbox")
def cleanup_document_outbox():
    with Database()._connect() as connection:
        rows = connection.execute(
            "SELECT document_id FROM document_cleanup_jobs "
            "WHERE status IN ('pending', 'failed') "
            "ORDER BY created_at LIMIT 100"
        ).fetchall()
    document_ids = [row["document_id"] for row in rows]
    for document_id in document_ids:
        cleanup_document.delay(document_id)
    return {"enqueued": len(document_ids)}

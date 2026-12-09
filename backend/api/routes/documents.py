from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api.dependencies import get_current_user
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application import create_rag_application
from backend.worker.tasks import cleanup_document
import logging

router = APIRouter(prefix="/documents", tags=["Documents"])
workspaces = WorkspaceRepository(Database())
logger = logging.getLogger(__name__)


def _serialize(document):
    return {
        "id": document.id, "filename": document.filename, "file_type": document.file_type,
        "file_size": document.file_size, "status": document.status,
        "chunk_count": document.chunk_count, "created_at": document.created_at,
        "updated_at": document.updated_at, "error_message": document.error_message,
        "workspace_id": document.workspace_id,
    }


def _validate_workspace(workspace_id, user_id):
    if not workspace_id or workspaces.get_for_user(workspace_id, user_id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")


@router.get("")
def list_documents(workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):
    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]
    _validate_workspace(workspace_id, current_user.id)
    app = create_rag_application()
    return {"documents": [_serialize(item) for item in app.document_repository.list_for_user(current_user.id, workspace_id)]}


@router.get("/{document_id}")
def get_document(document_id: str, workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):
    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]
    _validate_workspace(workspace_id, current_user.id)
    document = create_rag_application().document_repository.get_for_user(document_id, current_user.id, workspace_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return _serialize(document)


@router.delete("/{document_id}")
def delete_document(document_id: str, workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):
    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]
    _validate_workspace(workspace_id, current_user.id)
    app = create_rag_application()
    document = app.document_repository.get_for_user(document_id, current_user.id, workspace_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        if not app.document_repository.delete_for_user(document.id, current_user.id, workspace_id):
            raise RuntimeError("Document ownership changed during deletion.")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Document database record could not be deleted. Please retry.") from exc
    try:
        cleanup_document.delay(document.id)
    except Exception:
        logger.exception("Failed to enqueue cleanup for deleted document %s", document.id)
    return {"deleted": True, "document_id": document.id}

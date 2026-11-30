from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.dependencies import get_current_user
from backend.rag.application import create_rag_application
from backend.storage.document_storage import get_document_storage


router = APIRouter(prefix="/documents", tags=["Documents"])


def _serialize(document):
    return {
        "id": document.id,
        "filename": document.filename,
        "file_type": document.file_type,
        "file_size": document.file_size,
        "status": document.status,
        "chunk_count": document.chunk_count,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
        "error_message": document.error_message,
    }


@router.get("")
def list_documents(current_user=Depends(get_current_user)):
    application = create_rag_application()
    return {
        "documents": [
            _serialize(document)
            for document in application.document_repository.list_for_user(current_user.id)
        ]
    }


@router.get("/{document_id}")
def get_document(document_id: str, current_user=Depends(get_current_user)):
    application = create_rag_application()
    document = application.document_repository.get_for_user(
        document_id, current_user.id
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return _serialize(document)


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def delete_document(document_id: str, current_user=Depends(get_current_user)):
    application = create_rag_application()
    document = application.document_repository.get_for_user(
        document_id, current_user.id
    )
    # Deliberately return the same response for missing and foreign-owned IDs.
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        get_document_storage().delete_file(document.file_path)
        application.state.vector_store.delete_by_document_id(document.id)
        deleted = application.document_repository.delete_for_user(
            document.id, current_user.id
        )
        if not deleted:
            raise RuntimeError("Document ownership changed during deletion.")
        application.state.refresh_bm25_if_changed()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Document could not be fully deleted. Please retry.",
        ) from exc

    return {"deleted": True, "document_id": document.id}

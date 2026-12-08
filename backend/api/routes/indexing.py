from pathlib import Path
import tempfile
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from backend.api.dependencies import get_current_user
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application import create_rag_application
from backend.storage.document_storage import get_document_storage
from backend.worker.tasks import index_document

router = APIRouter(prefix="/index", tags=["Indexing"])
MAX_UPLOAD_SIZE = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx", ".pptx"}
workspaces = WorkspaceRepository(Database())


@router.post("", status_code=status.HTTP_202_ACCEPTED)
@router.post("/pdf", status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
async def index_file(
    file: UploadFile = File(...),
    workspace_id: str | None = Form(default=None),
    current_user=Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")
    safe_filename = Path(file.filename).name
    extension = Path(safe_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX and PPTX.")
    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]\n    if workspaces.get_for_user(workspace_id, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    total_size = 0
    storage_key = f"documents/{uuid4().hex}{extension}"
    temp_path = None
    stored = False
    document_id = None
    application = create_rag_application()
    storage = get_document_storage()
    try:
        with tempfile.NamedTemporaryFile(prefix="researchrag-upload-", suffix=extension, delete=False) as tmp:
            temp_path = Path(tmp.name)
            while True:
                block = await file.read(1024 * 1024)
                if not block:
                    break
                total_size += len(block)
                if total_size > MAX_UPLOAD_SIZE:
                    raise HTTPException(status_code=413, detail="File exceeds the 25 MB upload limit.")
                tmp.write(block)
        if total_size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        with temp_path.open("rb") as uploaded:
            storage.upload_fileobj(uploaded, storage_key)
        stored = True
        document = application.document_service.register(
            filename=safe_filename, file_path=storage_key, file_size=total_size,
            file_type=extension.lstrip("."), user_id=current_user.id,
            workspace_id=workspace_id,
        )
        document_id = document.id
        task = index_document.delay(document_id, storage_key)
        return {"status": "queued", "document_id": document_id, "task_id": task.id,
                "filename": safe_filename, "workspace_id": workspace_id}
    except HTTPException:
        raise
    except Exception as exc:
        if document_id is not None:
            application.delete_document_record(document_id)
        if stored:
            try:
                storage.delete_file(storage_key)
            except Exception:
                pass
        raise HTTPException(status_code=503, detail="Could not queue document indexing.") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        await file.close()

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.api.dependencies import get_current_user
from backend.api.schemas import QueryRequest
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application import create_rag_application

router = APIRouter(prefix="/query", tags=["Query"])
workspaces = WorkspaceRepository(Database())


@router.post("")
async def query_rag(request: QueryRequest, workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):\n    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]
    if workspaces.get_for_user(workspace_id, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    try:
        result = create_rag_application().query(
            question=request.question, conversation_context=request.conversation_context,
            user_id=current_user.id, workspace_id=workspace_id,
        )
        citations = [{
            "source_id": item.source_id, "source": item.source, "filename": item.source,
            "page": item.page, "chunk_id": item.chunk_id, "excerpt": item.excerpt, "score": item.score,
        } for item in result.get("citations", [])]
        return {"question": result["question"], "rewritten_query": result["rewritten_query"],
                "answer": result["answer"], "citations": citations}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="RAG query failed.") from exc

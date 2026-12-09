from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.api.dependencies import get_current_user
from backend.api.schemas import QueryRequest
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application import create_rag_application
from backend.rag.generation.prompt_templates import SYSTEM_PROMPT, build_prompt

router = APIRouter(prefix="/query", tags=["Query"])
workspaces = WorkspaceRepository(Database())


@router.post("/stream")
async def stream_query(
    request: QueryRequest,
    workspace_id: str | None = Query(None),
    current_user=Depends(get_current_user),
):
    workspace_id = workspace_id or workspaces.ensure_default(current_user.id)["id"]
    if workspaces.get_for_user(workspace_id, current_user.id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    application = create_rag_application()
    prepared = application.rag_service.prepare(
        question=request.question,
        conversation_context=request.conversation_context,
        user_id=current_user.id,
        workspace_id=workspace_id,
    )
    prompt = build_prompt(question=prepared["question"], context=prepared["context"])

    def generate():
        try:
            llm = getattr(application, "llm", None) or application.answer_generator.llm
            if llm is None:
                raise RuntimeError("LLM provider is not configured.")
            emitted = False
            for token in llm.stream(prompt=prompt, system_prompt=SYSTEM_PROMPT):
                if token:
                    emitted = True
                    yield token
            if not emitted:
                yield "The model returned an empty response."
        except Exception as exc:
            yield "[ERROR] Streaming provider failed."

    return StreamingResponse(generate(), media_type="text/plain")

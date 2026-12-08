from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.api.dependencies import get_current_user
from backend.database.database import Database
from backend.database.conversation_repository import ConversationRepository
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application import create_rag_application

router = APIRouter(prefix="/conversations", tags=["Conversation RAG"])
conversation_repository = ConversationRepository(Database())
workspaces = WorkspaceRepository(Database())


class ConversationQueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=10000)


def build_conversation_context(messages):
    if not messages:
        return None
    return "
".join(f"{message.role.upper()}: {message.content}" for message in messages)


@router.post("/{conversation_id}/query")
def query_conversation(conversation_id: str, request: ConversationQueryRequest,
                       current_user=Depends(get_current_user)):
    conversation = conversation_repository.get_for_user(conversation_id, current_user.id)
    if conversation is None or not conversation.workspace_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    previous = conversation_repository.get_recent_messages(conversation_id, limit=10)
    context = build_conversation_context(previous)
    user_message = conversation_repository.add_message(conversation_id, "user", question)
    try:
        result = create_rag_application().query(
            question=question, conversation_context=context, user_id=current_user.id,
            workspace_id=conversation.workspace_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="RAG query failed.") from exc
    answer = result.get("answer", "")
    if not answer:
        raise HTTPException(status_code=500, detail="RAG returned an empty answer.")
    citations = [{
        "source_id": c.source_id, "source": c.source, "filename": c.source,
        "page": c.page, "chunk_id": c.chunk_id, "excerpt": c.excerpt, "score": c.score,
    } for c in result.get("citations", [])]
    assistant = conversation_repository.add_message(
        conversation_id, "assistant", answer, citations=citations
    )
    return {"conversation_id": conversation_id, "question": question, "answer": answer,
            "rewritten_query": result.get("rewritten_query"), "queries": result.get("queries", []),
            "citations": citations,
            "messages": {"user": {"id": user_message.id, "role": user_message.role},
                         "assistant": {"id": assistant.id, "role": assistant.role}}}

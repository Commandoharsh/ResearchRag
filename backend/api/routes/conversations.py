from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.api.dependencies import get_current_user
from backend.database.database import Database
from backend.database.conversation_repository import ConversationRepository
from backend.database.workspace_repository import WorkspaceRepository

router = APIRouter(prefix="/conversations", tags=["Conversations"])
database = Database()
repository = ConversationRepository(database)
workspaces = WorkspaceRepository(database)


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=200)
    workspace_id: str | None = None


class AddMessageRequest(BaseModel):
    role: str
    content: str = Field(min_length=1, max_length=100000)


def _active_workspace(workspace_id, user_id):
    selected = workspace_id or workspaces.ensure_default(user_id)["id"]
    if workspaces.get_for_user(selected, user_id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return selected


def serialize_conversation(item):
    return {"id": item.id, "user_id": item.user_id, "title": item.title,
            "workspace_id": item.workspace_id, "created_at": item.created_at,
            "updated_at": item.updated_at}


def serialize_message(item):
    return {"id": item.id, "conversation_id": item.conversation_id, "role": item.role,
            "content": item.content, "created_at": item.created_at, "citations": item.citations or []}


@router.post("")
def create_conversation(request: CreateConversationRequest, current_user=Depends(get_current_user)):
    workspace_id = _active_workspace(request.workspace_id, current_user.id)
    item = repository.create(current_user.id, request.title, workspace_id)
    return {"conversation": serialize_conversation(item)}


@router.get("")
def list_conversations(workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):
    selected = _active_workspace(workspace_id, current_user.id)
    items = repository.list_for_user(current_user.id, selected)
    return {"conversations": [serialize_conversation(item) for item in items]}


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, workspace_id: str | None = Query(None),
                     current_user=Depends(get_current_user)):
    selected = _active_workspace(workspace_id, current_user.id)
    item = repository.get_for_user(conversation_id, current_user.id, selected)
    if item is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation": serialize_conversation(item),
            "messages": [serialize_message(message) for message in repository.get_messages(conversation_id)]}


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str, workspace_id: str | None = Query(None),
                        current_user=Depends(get_current_user)):
    selected = _active_workspace(workspace_id, current_user.id)
    if not repository.delete_for_user(conversation_id, current_user.id, selected):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"status": "deleted", "conversation_id": conversation_id}


@router.post("/{conversation_id}/messages")
def add_message(conversation_id: str, request: AddMessageRequest,
                workspace_id: str | None = Query(None), current_user=Depends(get_current_user)):
    selected = _active_workspace(workspace_id, current_user.id)
    if repository.get_for_user(conversation_id, current_user.id, selected) is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if request.role not in {"user", "assistant", "system"}:
        raise HTTPException(status_code=400, detail="Invalid message role.")
    return {"message": serialize_message(repository.add_message(
        conversation_id=conversation_id, role=request.role, content=request.content
    ))}


@router.get("/{conversation_id}/messages")
def get_messages(conversation_id: str, workspace_id: str | None = Query(None),
                 current_user=Depends(get_current_user)):
    selected = _active_workspace(workspace_id, current_user.id)
    if repository.get_for_user(conversation_id, current_user.id, selected) is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"messages": [serialize_message(message) for message in repository.get_messages(conversation_id)]}

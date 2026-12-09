from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.api.dependencies import get_current_user
from backend.database.database import Database
from backend.database.workspace_repository import WorkspaceRepository

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])
repository = WorkspaceRepository(Database())


class WorkspaceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


def _serialize(item):
    return {key: item[key] for key in ("id", "name", "created_at", "updated_at")}


@router.get("")
def list_workspaces(current_user=Depends(get_current_user)):
    repository.ensure_default(current_user.id)
    return {"workspaces": [_serialize(item) for item in repository.list_for_user(current_user.id)]}


@router.post("", status_code=201)
def create_workspace(request: WorkspaceRequest, current_user=Depends(get_current_user)):
    try:
        return {"workspace": _serialize(repository.create(current_user.id, request.name))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/{workspace_id}")
def rename_workspace(workspace_id: str, request: WorkspaceRequest, current_user=Depends(get_current_user)):
    try:
        item = repository.rename(workspace_id, current_user.id, request.name)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return {"workspace": _serialize(item)}


@router.delete("/{workspace_id}")
def delete_workspace(workspace_id: str, current_user=Depends(get_current_user)):
    try:
        deleted = repository.delete_empty(workspace_id, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return {"deleted": True, "workspace_id": workspace_id}

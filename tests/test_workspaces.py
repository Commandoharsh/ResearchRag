from datetime import datetime, timezone

from backend.database.database import Database
from backend.database.document_repository import DocumentRepository
from backend.database.document_service import DocumentService
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.ingestion.document_loader import DocumentLoader


def _create_user(database, user_id):
    now = datetime.now(timezone.utc).isoformat()
    with database._connect() as connection:
        connection.execute(
            "INSERT INTO users (id, email, password_hash, is_active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, f"{user_id}@example.test", "hash", 1, now, now),
        )
        connection.commit()


def test_workspaces_are_owned_and_isolated(tmp_path):
    database = Database(str(tmp_path / "workspaces.db"))
    _create_user(database, "user-a")
    _create_user(database, "user-b")
    repository = WorkspaceRepository(database)

    first = repository.ensure_default("user-a")
    second = repository.create("user-a", "Datasets")
    foreign = repository.ensure_default("user-b")

    assert repository.get_for_user(first["id"], "user-a") is not None
    assert repository.get_for_user(first["id"], "user-b") is None
    assert [item["id"] for item in repository.list_for_user("user-a")] == [first["id"], second["id"]]
    assert repository.get_for_user(foreign["id"], "user-a") is None


def test_documents_are_listed_only_in_their_workspace(tmp_path):
    database = Database(str(tmp_path / "documents.db"))
    _create_user(database, "user-a")
    workspaces = WorkspaceRepository(database)
    first = workspaces.ensure_default("user-a")
    second = workspaces.create("user-a", "Finance")
    service = DocumentService(DocumentRepository(database))

    service.register("paper.pdf", "storage/paper.pdf", 100, "pdf", "user-a", first["id"])
    service.register("ledger.csv", "storage/ledger.csv", 50, "csv", "user-a", second["id"])

    assert [item.filename for item in service.list_for_user("user-a", first["id"])] == ["paper.pdf"]
    assert [item.filename for item in service.list_for_user("user-a", second["id"])] == ["ledger.csv"]


def test_workspace_cannot_be_deleted_while_it_contains_documents(tmp_path):
    database = Database(str(tmp_path / "delete.db"))
    _create_user(database, "user-a")
    workspaces = WorkspaceRepository(database)
    workspace = workspaces.ensure_default("user-a")
    DocumentService(DocumentRepository(database)).register(
        "notes.txt", "storage/notes.txt", 12, "txt", "user-a", workspace["id"]
    )

    try:
        workspaces.delete_empty(workspace["id"], "user-a")
    except ValueError as exc:
        assert "documents and conversations" in str(exc)
    else:
        raise AssertionError("Non-empty workspace should not be deleted.")


def test_text_loader_keeps_workspace_metadata(tmp_path):
    source = tmp_path / "notes.md"
    source.write_text("# Research\nWorkspace-aware ingestion", encoding="utf-8")

    documents = DocumentLoader().load(
        str(source), document_id="doc-1", user_id="user-a", workspace_id="workspace-1"
    )

    assert len(documents) == 1
    assert documents[0].metadata["workspace_id"] == "workspace-1"
    assert documents[0].metadata["user_id"] == "user-a"
    assert documents[0].metadata["file_type"] == "md"

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.database.database import Database
from backend.database.document_repository import DocumentRepository
from backend.database.models import DocumentRecord
from backend.database.workspace_repository import WorkspaceRepository
from backend.rag.application_state import ApplicationState
from backend.rag.chunking.chunk import Chunk
from backend.rag.retrieval.bm25_retriever import BM25Retriever


def test_bm25_fingerprint_detects_same_size_replacement():
    retriever = BM25Retriever()
    initial = [
        Chunk("alpha text", {"source": "a.pdf", "page": "1", "chunk_index": "0"}),
        Chunk("beta text", {"source": "b.pdf", "page": "1", "chunk_index": "0"}),
    ]
    retriever.index(initial)
    initial_fingerprint = retriever.get_fingerprint()

    replacement = [
        Chunk("gamma text", {"source": "c.pdf", "page": "1", "chunk_index": "0"}),
        Chunk("delta text", {"source": "d.pdf", "page": "1", "chunk_index": "0"}),
    ]
    retriever.index(replacement)

    assert retriever.get_fingerprint() != initial_fingerprint
    results = retriever.retrieve("gamma", top_k=2)
    assert "gamma" in results[0].content
    assert all("alpha" not in item.content for item in results)


def test_application_state_refreshes_on_fingerprint_change(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "backend.rag.application_state.EmbeddingModel",
        lambda: SimpleNamespace(),
    )
    monkeypatch.setattr(
        "backend.rag.application_state.VectorStore",
        lambda **kwargs: SimpleNamespace(
            count_chunks=lambda: 2,
            get_all_chunks=lambda: [
                Chunk("c", {"document_id": "d1", "source": "c.pdf", "page": "1", "chunk_index": "0"}),
                Chunk("d", {"document_id": "d2", "source": "d.pdf", "page": "1", "chunk_index": "0"}),
            ],
            close=lambda: None,
        ),
    )

    state = ApplicationState()
    assert state.refresh_bm25_if_changed() is False

    state.vector_store.get_all_chunks = lambda: [
        Chunk("e", {"document_id": "d3", "source": "e.pdf", "page": "1", "chunk_index": "0"}),
        Chunk("f", {"document_id": "d4", "source": "f.pdf", "page": "1", "chunk_index": "0"}),
    ]
    assert state.refresh_bm25_if_changed() is True
    assert "e" in state.bm25_retriever.retrieve("e", top_k=1)[0].content


def test_document_delete_is_database_first_and_records_cleanup(tmp_path):
    db = Database(str(tmp_path / "delete.db"))
    with db._connect() as connection:
        connection.execute(
            "INSERT INTO users (id,email,password_hash,is_active,created_at,updated_at) VALUES (?, ?, ?, 1, ?, ?)",
            ("u1", "u1@example.com", "hash", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO workspaces (id,user_id,name,created_at,updated_at) VALUES (?, ?, ?, ?, ?)",
            ("w1", "u1", "Work", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
        connection.commit()

    repository = DocumentRepository(db)
    document = DocumentRecord(
        id="d1", filename="test.pdf", file_path="documents/test.pdf",
        file_type="pdf", file_size=100, status="indexed", chunk_count=2,
        created_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        updated_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        error_message=None, user_id="u1", workspace_id="w1",
    )
    repository.create(document)
    assert repository.delete_for_user("d1", "u1", "w1") is True
    assert repository.get("d1") is None

    with db._connect() as connection:
        job = connection.execute(
            "SELECT document_id, file_path, status FROM document_cleanup_jobs WHERE document_id = ?",
            ("d1",),
        ).fetchone()
    assert dict(job) == {
        "document_id": "d1",
        "file_path": "documents/test.pdf",
        "status": "pending",
    }
    assert repository.delete_for_user("d1", "u1", "w1") is False


def test_workspace_delete_conflicts_with_documents(tmp_path):
    db = Database(str(tmp_path / "workspace.db"))
    workspaces = WorkspaceRepository(db)
    with db._connect() as connection:
        connection.execute(
            "INSERT INTO users (id,email,password_hash,is_active,created_at,updated_at) VALUES (?, ?, ?, 1, ?, ?)",
            ("u1", "u1@example.com", "hash", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
        connection.commit()
    workspace = workspaces.create("u1", "Work")
    with db._connect() as connection:
        connection.execute(
            "INSERT INTO documents (id,filename,file_path,file_type,file_size,status,chunk_count,created_at,updated_at,error_message,user_id,workspace_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)",
            ("d1", "test.pdf", "documents/test.pdf", "pdf", 10, "indexed", 1,
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00", "u1", workspace["id"]),
        )
        connection.commit()
    with pytest.raises(ValueError, match="Move or delete"):
        workspaces.delete_empty(workspace["id"], "u1")


def test_document_repository_rejects_invalid_workspace(tmp_path):
    db = Database(str(tmp_path / "invalid-workspace.db"))
    repository = DocumentRepository(db)
    document = DocumentRecord(
        id="d1", filename="test.pdf", file_path="documents/test.pdf",
        file_type="pdf", file_size=100, status="uploaded", chunk_count=0,
        created_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        updated_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        error_message=None, user_id="u1", workspace_id="missing",
    )
    with pytest.raises(ValueError, match="Invalid workspace"):
        repository.create(document)


def test_bm25_snapshot_is_atomic_on_index_replacement():
    retriever = BM25Retriever()
    retriever.index([
        Chunk("A first", {"source": "a.pdf", "page": "1", "chunk_index": "0"}),
        Chunk("B second", {"source": "b.pdf", "page": "1", "chunk_index": "0"}),
    ])
    retriever.index([
        Chunk("C third", {"source": "c.pdf", "page": "1", "chunk_index": "0"}),
        Chunk("D fourth", {"source": "d.pdf", "page": "1", "chunk_index": "0"}),
    ])
    contents = [item.content for item in retriever.retrieve("C", top_k=2)]
    assert "C third" in contents
    assert "A first" not in contents


def test_registration_hides_database_exception(monkeypatch):
    from fastapi.testclient import TestClient
    import backend.api.routes.auth as auth_routes
    from backend.main import app

    def fail_register(*args, **kwargs):
        raise RuntimeError("postgres://secret internal SQL path")

    monkeypatch.setattr(auth_routes.auth_service, "register", fail_register)
    response = TestClient(app).post(
        "/auth/register",
        json={"email": "bugfix@example.com", "password": "Password123"},
    )
    assert response.status_code == 500
    assert response.json()["detail"] == "Registration failed due to an internal server error."
    assert "postgres://" not in response.text
    assert "SQL" not in response.text


def test_stream_provider_resolution(monkeypatch):
    from fastapi.testclient import TestClient
    import backend.api.routes.stream as stream_routes
    from backend.main import app

    provider = Mock()
    provider.stream.return_value = iter(["Hel", "lo"])
    application = SimpleNamespace(
        llm=provider,
        answer_generator=SimpleNamespace(llm=provider),
        rag_service=SimpleNamespace(
            prepare=lambda **kwargs: {"question": kwargs["question"], "context": "context"}
        ),
    )
    monkeypatch.setattr(stream_routes, "create_rag_application", lambda: application)

    response = TestClient(app).post(
        "/query/stream",
        params={"workspace_id": "w1"},
        json={"question": "hello"},
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code in {401, 403}


def test_stream_success_uses_resolved_llm(monkeypatch):
    from fastapi.testclient import TestClient
    import backend.api.routes.stream as stream_routes
    from backend.api.dependencies import get_current_user
    from backend.main import app

    provider = Mock()
    provider.stream.return_value = iter(["Hello", " world"])
    application = SimpleNamespace(
        llm=provider,
        answer_generator=SimpleNamespace(llm=provider),
        rag_service=SimpleNamespace(
            prepare=lambda **kwargs: {"question": kwargs["question"], "context": "context"}
        ),
    )
    monkeypatch.setattr(stream_routes, "create_rag_application", lambda: application)
    monkeypatch.setattr(
        stream_routes.workspaces,
        "ensure_default",
        lambda user_id: {"id": "w1"},
    )
    monkeypatch.setattr(
        stream_routes.workspaces,
        "get_for_user",
        lambda workspace_id, user_id: {"id": "w1"},
    )
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="u1")
    try:
        response = TestClient(app).post(
            "/query/stream",
            params={"workspace_id": "w1"},
            json={"question": "hello"},
        )
        assert response.status_code == 200
        assert "Hello world" in response.text
        provider.stream.assert_called_once()
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_cleanup_outbox_drainer_enqueues_pending_jobs(tmp_path, monkeypatch):
    import backend.worker.tasks as worker_tasks

    db = Database(str(tmp_path / "cleanup.db"))
    with db._connect() as connection:
        connection.execute(
            "INSERT INTO document_cleanup_jobs "
            "(id,document_id,file_path,status,attempt_count,error_message,created_at,updated_at)"
            " VALUES (?, ?, ?, 'pending', 0, NULL, ?, ?)",
            ("j1", "d1", "documents/d1.pdf",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
        connection.commit()

    enqueued = []
    monkeypatch.setattr(worker_tasks, "Database", lambda: db)
    monkeypatch.setattr(
        worker_tasks.cleanup_document,
        "delay",
        lambda document_id: enqueued.append(document_id),
    )
    result = worker_tasks.cleanup_document_outbox.run()
    assert result["enqueued"] == 1
    assert enqueued == ["d1"]

from backend.database.database import Database
from backend.database.document_repository import DocumentRepository
from backend.database.document_service import DocumentService


def build_service(tmp_path):
    database = Database(str(tmp_path / "ownership.db"))
    repository = DocumentRepository(database)
    return DocumentService(repository), repository


def test_documents_are_listed_only_for_their_owner(tmp_path):
    service, repository = build_service(tmp_path)
    alice = service.register("alice.pdf", "objects/alice.pdf", 10, user_id="alice")
    service.register("bob.pdf", "objects/bob.pdf", 20, user_id="bob")

    assert [item.id for item in repository.list_for_user("alice")] == [alice.id]
    assert repository.list_for_user("bob")[0].filename == "bob.pdf"


def test_user_cannot_get_or_delete_another_users_document(tmp_path):
    service, repository = build_service(tmp_path)
    document = service.register(
        "private.pdf", "objects/private.pdf", 10, user_id="alice"
    )

    assert repository.get_for_user(document.id, "bob") is None
    assert repository.delete_for_user(document.id, "bob") is False
    assert repository.get_for_user(document.id, "alice") is not None


def test_owner_can_delete_document(tmp_path):
    service, repository = build_service(tmp_path)
    document = service.register(
        "mine.pdf", "objects/mine.pdf", 10, user_id="alice"
    )

    assert repository.delete_for_user(document.id, "alice") is True
    assert repository.get(document.id) is None


def test_legacy_unowned_documents_are_not_exposed_to_users(tmp_path):
    service, repository = build_service(tmp_path)
    legacy = service.register("legacy.pdf", "objects/legacy.pdf", 10)

    assert repository.list_for_user("alice") == []
    assert repository.get_for_user(legacy.id, "alice") is None

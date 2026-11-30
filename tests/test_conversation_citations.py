from backend.database.database import Database
from backend.database.conversation_repository import ConversationRepository


def test_message_citations_are_persisted_and_restored(tmp_path):
    repository = ConversationRepository(Database(str(tmp_path / "messages.db")))
    conversation = repository.create("user-1", "Research session")
    citations = [{
        "source_id": 1,
        "filename": "paper.pdf",
        "page": "3",
        "chunk_id": "doc-paper-3-0",
        "excerpt": "Relevant evidence.",
    }]

    repository.add_message(
        conversation.id,
        role="assistant",
        content="A cited claim [SOURCE 1].",
        citations=citations,
    )

    messages = repository.get_messages(conversation.id)
    assert messages[0].citations == citations

from datetime import datetime, timezone

from backend.database.database import Database
from backend.database.conversation_repository import ConversationRepository


def test_message_citations_are_persisted_and_restored(tmp_path):
    database = Database(str(tmp_path / "messages.db"))
    now = datetime.now(timezone.utc).isoformat()
    with database._connect() as connection:
        connection.execute(
            """
            INSERT INTO users (
                id, email, password_hash, is_active, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("user-1", "user@example.test", "not-a-real-hash", 1, now, now),
        )
        connection.commit()

    repository = ConversationRepository(database)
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

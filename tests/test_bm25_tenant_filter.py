from backend.rag.chunking.chunk import Chunk
from backend.rag.retrieval.bm25_retriever import BM25Retriever


def test_bm25_retrieval_is_scoped_to_authenticated_user():
    retriever = BM25Retriever()
    retriever.index([
        Chunk("private astronomy paper about exoplanets", {
            "source": "alice.pdf", "user_id": "alice"
        }),
        Chunk("private astronomy paper about black holes", {
            "source": "bob.pdf", "user_id": "bob"
        }),
    ])

    results = retriever.retrieve("astronomy paper", top_k=5, user_id="alice")

    assert results
    assert all(result.metadata["user_id"] == "alice" for result in results)
    assert all(result.metadata["source"] != "bob.pdf" for result in results)


def test_bm25_excludes_legacy_unowned_chunks_for_authenticated_user():
    retriever = BM25Retriever()
    retriever.index([
        Chunk("legacy research about astronomy", {"source": "legacy.pdf"}),
        Chunk("alice research about astronomy", {
            "source": "alice.pdf", "user_id": "alice"
        }),
    ])

    results = retriever.retrieve("astronomy", user_id="alice")

    assert len(results) == 1
    assert results[0].metadata["user_id"] == "alice"


def test_authenticated_user_with_empty_index_gets_no_results():
    retriever = BM25Retriever()
    retriever.index([])
    assert retriever.retrieve("astronomy", user_id="alice") == []

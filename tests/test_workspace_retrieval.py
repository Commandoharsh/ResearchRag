from backend.rag.chunking.chunk import Chunk
from backend.rag.retrieval.bm25_retriever import BM25Retriever


def test_bm25_retrieval_is_scoped_to_active_workspace():
    chunks = [
        Chunk(content="neural networks for medical image analysis", metadata={
            "user_id": "user-1", "workspace_id": "research", "source": "research.pdf",
        }),
        Chunk(content="neural networks for sales forecasting", metadata={
            "user_id": "user-1", "workspace_id": "business", "source": "sales.txt",
        }),
        Chunk(content="neural networks for medical diagnosis", metadata={
            "user_id": "user-2", "workspace_id": "research", "source": "private.pdf",
        }),
    ]
    retriever = BM25Retriever()
    retriever.index(chunks)

    results = retriever.retrieve(
        "neural networks medical", top_k=10, user_id="user-1", workspace_id="research"
    )

    assert results
    assert all(item.metadata["user_id"] == "user-1" for item in results)
    assert all(item.metadata["workspace_id"] == "research" for item in results)

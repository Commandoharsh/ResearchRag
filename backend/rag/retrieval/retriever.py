from backend.rag.embeddings.embedding_model import EmbeddingModel
from backend.rag.retrieval.vector_store import VectorStore
from backend.rag.retrieval.retrieval_result import RetrievalResult


class SemanticRetriever:
    def __init__(self, embedding_model=None, vector_store=None):
        self.embedding_model = embedding_model or EmbeddingModel()
        self.vector_store = vector_store or VectorStore()

    def retrieve(self, query, top_k=5, user_id=None, workspace_id=None):
        if not query.strip():
            raise ValueError("Query cannot be empty.")
        embedding = self.embedding_model.encode_single(query)
        if user_id is None and workspace_id is None:
            results = self.vector_store.search(embedding, limit=top_k)
        else:
            results = self.vector_store.search(
                embedding, limit=top_k, user_id=user_id, workspace_id=workspace_id
            )
        formatted = []
        for result in results:
            payload = result.payload or {}
            metadata = payload.get("metadata", {})
            chunk_id = (
                f"{metadata.get('document_id', '')}_{metadata.get('source', 'unknown')}_"
                f"{metadata.get('page', metadata.get('sheet', 'unknown'))}_"
                f"{metadata.get('chunk_index', '0')}"
            ).lstrip("_")
            formatted.append(RetrievalResult(
                chunk_id=chunk_id, content=payload.get("content", ""),
                score=float(result.score), metadata=metadata,
            ))
        return formatted

from rank_bm25 import BM25Okapi
from backend.rag.retrieval.retrieval_result import RetrievalResult


class BM25Retriever:
    def __init__(self):
        self.chunks = []
        self.bm25 = None

    def index(self, chunks):
        self.chunks = list(chunks)
        self.bm25 = BM25Okapi([chunk.content.lower().split() for chunk in self.chunks]) if self.chunks else None

    def retrieve(self, query, top_k=5, user_id=None, workspace_id=None):
        if not query.strip():
            raise ValueError("Query cannot be empty.")
        if top_k <= 0:
            return []
        if self.bm25 is None:
            if user_id is not None:
                return []
            raise ValueError("BM25 retriever has not been indexed.")
        scores = self.bm25.get_scores(query.lower().split())
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results = []
        for index in ranked:
            chunk = self.chunks[index]
            metadata = chunk.metadata or {}
            if user_id is not None and metadata.get("user_id") != user_id:
                continue
            if workspace_id is not None and metadata.get("workspace_id") != workspace_id:
                continue
            results.append(RetrievalResult(
                chunk_id=chunk.chunk_id, content=chunk.content,
                score=float(scores[index]), metadata=metadata,
            ))
            if len(results) >= top_k:
                break
        return results

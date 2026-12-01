from rank_bm25 import BM25Okapi

from backend.rag.retrieval.retrieval_result import RetrievalResult


class BM25Retriever:
    def __init__(self):
        self.chunks = []
        self.bm25 = None

    def index(self, chunks):
        self.chunks = list(chunks)
        if not self.chunks:
            self.bm25 = None
            return
        tokenized_documents = [chunk.content.lower().split() for chunk in self.chunks]
        self.bm25 = BM25Okapi(tokenized_documents)

    def retrieve(self, query: str, top_k: int = 5, user_id: str | None = None):
        if not query.strip():
            raise ValueError("Query cannot be empty.")
        if self.bm25 is None:
            # A signed-in user with an empty knowledge base should receive no
            # results, while legacy unscoped callers retain the old error.
            if user_id is not None:
                return []
            raise ValueError("BM25 retriever has not been indexed.")
        if top_k <= 0:
            return []

        tokenized_query = query.lower().split()
        scores = self.bm25.get_scores(tokenized_query)
        ranked_indices = sorted(
            range(len(scores)), key=lambda index: scores[index], reverse=True
        )

        results = []
        for index in ranked_indices:
            chunk = self.chunks[index]
            if user_id is not None and chunk.metadata.get("user_id") != user_id:
                continue
            results.append(
                RetrievalResult(
                    chunk_id=chunk.chunk_id,
                    content=chunk.content,
                    score=float(scores[index]),
                    metadata=chunk.metadata,
                )
            )
            if len(results) >= top_k:
                break
        return results

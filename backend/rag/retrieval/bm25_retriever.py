from rank_bm25 import BM25Okapi
from hashlib import sha256
from threading import RLock
import json
from backend.rag.retrieval.retrieval_result import RetrievalResult


class BM25Retriever:
    def __init__(self):
        self.chunks = []
        self.bm25 = None
        self._lock = RLock()
        self._fingerprint = None

    def index(self, chunks):
        chunk_list = list(chunks)
        fingerprint = self.fingerprint(chunk_list)
        bm25 = BM25Okapi([chunk.content.lower().split() for chunk in chunk_list]) if chunk_list else None
        with self._lock:
            self.chunks = chunk_list
            self.bm25 = bm25
            self._fingerprint = fingerprint

    @staticmethod
    def fingerprint(chunks):
        payload = [
            {
                "chunk_id": chunk.chunk_id,
                "content": chunk.content,
                "metadata": dict(chunk.metadata or {}),
            }
            for chunk in chunks
        ]
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()

    def get_fingerprint(self):
        with self._lock:
            return self._fingerprint

    def retrieve(self, query, top_k=5, user_id=None, workspace_id=None):
        if not query.strip():
            raise ValueError("Query cannot be empty.")
        if top_k <= 0:
            return []
        with self._lock:
            bm25 = self.bm25
            chunks = list(self.chunks)
        if bm25 is None:
            if user_id is not None:
                return []
            raise ValueError("BM25 retriever has not been indexed.")
        scores = bm25.get_scores(query.lower().split())
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results = []
        for index in ranked:
            chunk = chunks[index]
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

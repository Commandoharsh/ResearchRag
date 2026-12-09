from backend.rag.embeddings.embedding_model import EmbeddingModel
from backend.rag.retrieval.vector_store import VectorStore
from backend.rag.retrieval.bm25_retriever import BM25Retriever
from threading import RLock


class ApplicationState:
    def __init__(self):
        self.embedding_model = EmbeddingModel()
        self.vector_store = VectorStore(
            collection_name="research_documents",
            vector_size=384,
            storage_path="data/qdrant",
        )
        self.bm25_retriever = BM25Retriever()
        self._bm25_chunk_count = -1
        self._bm25_fingerprint = None
        self._bm25_refresh_lock = RLock()
        self.refresh_bm25_if_changed()
        self.initialized = True

    def refresh_bm25_if_changed(self):
        """Refresh the process-local BM25 index after another worker adds vectors."""
        if not hasattr(self, "_bm25_refresh_lock"):
            self._bm25_refresh_lock = RLock()
        if not hasattr(self, "_bm25_fingerprint"):
            self._bm25_fingerprint = None
        with self._bm25_refresh_lock:
            current_count = self.vector_store.count_chunks()
            chunks = self.vector_store.get_all_chunks()
            fingerprint = self.bm25_retriever.fingerprint(chunks)
            if fingerprint != self._bm25_fingerprint:
                self.bm25_retriever.index(chunks)
                self._bm25_fingerprint = fingerprint
                self._bm25_chunk_count = current_count
                return True
            self._bm25_chunk_count = current_count
            return False

    def close(self):
        self.vector_store.close()

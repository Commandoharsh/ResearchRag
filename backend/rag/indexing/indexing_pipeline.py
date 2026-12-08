from pathlib import Path

from backend.rag.ingestion.document_loader import DocumentLoader
from backend.rag.chunking.chunker import Chunker
from backend.rag.embeddings.embedding_model import EmbeddingModel
from backend.rag.retrieval.vector_store import VectorStore
from backend.rag.retrieval.bm25_retriever import BM25Retriever


class IndexingPipeline:
    def __init__(self, embedding_model=None, vector_store=None, bm25_retriever=None,
                 chunk_size: int = 1000, chunk_overlap: int = 150):
        self.document_loader = DocumentLoader()
        self.chunker = Chunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.embedding_model = embedding_model or EmbeddingModel()
        self.vector_store = vector_store or VectorStore()
        self.bm25_retriever = bm25_retriever or BM25Retriever()

    def index_file(self, file_path: str, document_id=None, user_id=None, workspace_id=None):
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Document not found: {file_path}")
        documents = self.document_loader.load(
            str(path), document_id=document_id, user_id=user_id, workspace_id=workspace_id
        )
        chunks = []
        for document in documents:
            chunks.extend(self.chunker.chunk_document(document))
        if not chunks:
            raise ValueError("No text could be extracted from this file.")
        embeddings = self.embedding_model.encode([chunk.content for chunk in chunks])
        self.vector_store.add_chunks(chunks, embeddings)
        all_chunks = self.vector_store.get_all_chunks()
        self.bm25_retriever.index(all_chunks)
        return {
            "file": path.name, "file_type": path.suffix.lower().lstrip("."),
            "documents": len(documents), "chunks": len(chunks),
            "total_indexed_chunks": len(all_chunks),
            "embedding_dimension": embeddings.shape[1],
        }

    def index_pdf(self, file_path: str, document_id=None, user_id=None):
        return self.index_file(file_path, document_id=document_id, user_id=user_id)

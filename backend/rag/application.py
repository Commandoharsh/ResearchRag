from pathlib import Path

from backend.database.database import Database
from backend.database.document_repository import DocumentRepository
from backend.database.document_service import DocumentService
from backend.rag.application_state import ApplicationState
from backend.rag.indexing.indexing_pipeline import IndexingPipeline
from backend.rag.retrieval.retriever import SemanticRetriever
from backend.rag.retrieval.hybrid_retriever import HybridRetriever
from backend.rag.retrieval.reranker import Reranker
from backend.rag.retrieval.reranking_pipeline import RerankingPipeline
from backend.rag.generation.answer_generator import AnswerGenerator
from backend.rag.generation.provider_factory import create_llm_provider
from backend.rag.rag_service import RAGService


class RAGApplication:
    def __init__(self):
        self.state = ApplicationState()
        self.database = Database()
        self.document_repository = DocumentRepository(self.database)
        self.document_service = DocumentService(self.document_repository)
        self.indexing_pipeline = IndexingPipeline(
            embedding_model=self.state.embedding_model,
            vector_store=self.state.vector_store,
            bm25_retriever=self.state.bm25_retriever,
        )
        self.semantic_retriever = SemanticRetriever(
            embedding_model=self.state.embedding_model,
            vector_store=self.state.vector_store,
        )
        self.hybrid_retriever = HybridRetriever(
            semantic_retriever=self.semantic_retriever,
            bm25_retriever=self.state.bm25_retriever,
        )
        self.reranker = Reranker()
        self.reranking_pipeline = RerankingPipeline(
            retriever=self.hybrid_retriever, reranker=self.reranker
        )
        self.llm = create_llm_provider()
        self.answer_generator = AnswerGenerator(llm=self.llm)
        self.rag_service = RAGService(
            retriever=self.reranking_pipeline,
            answer_generator=self.answer_generator,
        )

    def index_pdf(self, file_path: str, stored_file_path: str | None = None):
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        if path.suffix.lower() != ".pdf":
            raise ValueError("Only PDF files are supported.")
        document = self.document_service.register(
            filename=path.name,
            file_path=stored_file_path or str(path),
            file_size=path.stat().st_size,
            file_type="pdf",
        )
        try:
            self.document_service.mark_indexing(document.id)
            # This direct local helper is not user-scoped; authenticated uploads
            # use index_registered_pdf and carry both document and user IDs.
            result = self.indexing_pipeline.index_pdf(str(path))
            self.document_service.mark_indexed(document.id, result["chunks"])
            result.update({"document_id": document.id, "status": "indexed"})
            return result
        except Exception as exc:
            self.document_service.mark_failed(document.id, str(exc))
            raise

    def index_registered_pdf(self, document_id: str, file_path: str):
        path = Path(file_path)
        if not path.is_file() or path.suffix.lower() != ".pdf":
            raise ValueError("A valid PDF file is required.")
        document = self.get_document(document_id)
        if document is None:
            raise LookupError(f"Document {document_id} no longer exists.")
        try:
            self.document_service.mark_indexing(document_id)
            result = self.indexing_pipeline.index_pdf(
                str(path), document_id=document_id, user_id=document.user_id
            )
            if self.get_document(document_id) is None:
                self.state.vector_store.delete_by_document_id(document_id)
                raise LookupError(f"Document {document_id} was deleted during indexing.")
            self.document_service.mark_indexed(document_id, result["chunks"])
            result.update({"document_id": document_id, "status": "indexed"})
            return result
        except Exception as exc:
            if self.get_document(document_id) is not None:
                self.document_service.mark_failed(document_id, str(exc))
            raise

    def query(self, question: str, conversation_context=None, user_id: str | None = None):
        self.state.refresh_bm25_if_changed()
        kwargs = {
            "question": question,
            "conversation_context": conversation_context,
        }
        if user_id is not None:
            kwargs["user_id"] = user_id
        return self.rag_service.query(**kwargs)

    def get_document(self, document_id: str):
        return self.document_repository.get(document_id)

    def list_documents(self):
        return self.document_repository.list()

    def delete_document_record(self, document_id: str):
        self.document_repository.delete(document_id)

    def close(self):
        self.state.close()


_application = None


def create_rag_application():
    global _application
    if _application is None:
        _application = RAGApplication()
    return _application

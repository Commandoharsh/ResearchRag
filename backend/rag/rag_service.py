import time

from backend.config import settings
from backend.rag.query.query_preprocessor import QueryPreprocessor
from backend.rag.query.query_rewriter import QueryRewriter
from backend.rag.query.multi_query import MultiQueryGenerator
from backend.rag.retrieval.rrf import reciprocal_rank_fusion
from backend.rag.retrieval.deduplicator import ResultDeduplicator
from backend.rag.generation.answer_generator import AnswerGenerator
from backend.rag.generation.citation_service import CitationService
from backend.rag.generation.context_compressor import ContextCompressor
from backend.rag.generation.context_orderer import ContextOrderer
from backend.rag.generation.context_builder import ContextBuilder
from backend.rag.metrics import RAGMetrics


class RAGService:
    def __init__(self, retriever, answer_generator: AnswerGenerator):
        self.retriever = retriever
        self.answer_generator = answer_generator
        self.query_preprocessor = QueryPreprocessor()
        self.query_rewriter = QueryRewriter()
        self.multi_query_generator = MultiQueryGenerator()
        self.deduplicator = ResultDeduplicator()
        self.context_compressor = ContextCompressor()
        self.context_orderer = ContextOrderer()
        self.context_builder = ContextBuilder()
        self.citation_service = CitationService()
        self.last_metrics = RAGMetrics()

    def prepare(
        self,
        question: str,
        conversation_context: str | None = None,
        user_id: str | None = None,
    ):
        metrics = RAGMetrics()
        total_start = time.perf_counter()

        start = time.perf_counter()
        question = self.query_preprocessor.preprocess(question)
        metrics.preprocessing_ms = (time.perf_counter() - start) * 1000

        start = time.perf_counter()
        rewritten_query = self.query_rewriter.rewrite(question, conversation_context)
        metrics.rewriting_ms = (time.perf_counter() - start) * 1000

        start = time.perf_counter()
        queries = self.multi_query_generator.generate(rewritten_query, num_queries=3)
        metrics.rewriting_ms += (time.perf_counter() - start) * 1000

        start = time.perf_counter()
        all_results = []
        for generated_query in queries:
            retrieval_kwargs = {
                "retrieval_k": settings.RAG_RETRIEVAL_K,
                "final_k": settings.RAG_RETRIEVAL_K,
            }
            if user_id is not None:
                retrieval_kwargs["user_id"] = user_id
            results = self.retriever.retrieve(generated_query, **retrieval_kwargs)
            all_results.append(results)
        metrics.retrieval_ms = (time.perf_counter() - start) * 1000
        metrics.retrieved_documents = sum(len(results) for results in all_results)

        start = time.perf_counter()
        results = reciprocal_rank_fusion(all_results, top_k=settings.RAG_TOP_K)
        metrics.fusion_ms = (time.perf_counter() - start) * 1000
        results = self.deduplicator.deduplicate(results)
        results = self.context_orderer.order(results)

        start = time.perf_counter()
        for result in results:
            result.content = self.context_compressor.compress(
                rewritten_query, result.content
            )
        metrics.compression_ms = (time.perf_counter() - start) * 1000
        metrics.final_documents = len(results)
        context = self.context_builder.build(results)
        metrics.total_ms = (time.perf_counter() - total_start) * 1000
        self.last_metrics = metrics
        return {
            "question": question,
            "rewritten_query": rewritten_query,
            "queries": queries,
            "results": results,
            "context": context,
            "metrics": metrics,
        }

    def query(
        self,
        question: str,
        conversation_context: str | None = None,
        user_id: str | None = None,
    ):
        total_start = time.perf_counter()
        prepare_kwargs = {
            "question": question,
            "conversation_context": conversation_context,
        }
        if user_id is not None:
            prepare_kwargs["user_id"] = user_id
        prepared = self.prepare(**prepare_kwargs)

        generation_start = time.perf_counter()
        answer = self.answer_generator.generate(
            question=prepared["question"], context=prepared["context"]
        )
        generation_ms = (time.perf_counter() - generation_start) * 1000

        response = self.citation_service.build_response(
            answer=answer, results=prepared["results"]
        )
        metrics = prepared["metrics"]
        metrics.generation_ms = generation_ms
        metrics.total_ms = (time.perf_counter() - total_start) * 1000
        self.last_metrics = metrics
        return {
            "question": prepared["question"],
            "rewritten_query": prepared["rewritten_query"],
            "queries": prepared["queries"],
            "answer": response.answer,
            "citations": response.citations,
            "results": prepared["results"],
            "context": prepared["context"],
            "metrics": metrics,
        }

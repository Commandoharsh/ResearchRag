from backend.rag.generation.response import Citation, RAGResponse


class ResponseBuilder:
    def build(self, answer: str, results, citation_ids: list[int]) -> RAGResponse:
        citations = []
        for citation_id in citation_ids:
            index = citation_id - 1
            if index < 0 or index >= len(results):
                continue
            result = results[index]
            metadata = getattr(result, "metadata", None) or {}
            content = getattr(result, "content", "") or ""
            score = getattr(result, "score", 0.0) or 0.0
            citations.append(
                Citation(
                    source=metadata.get("source", "unknown"),
                    page=str(metadata.get("page", "unknown")),
                    chunk_id=result.chunk_id,
                    source_id=citation_id,
                    excerpt=content[:420],
                    score=float(score),
                )
            )
        return RAGResponse(answer=answer, citations=citations)

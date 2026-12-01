from backend.rag.generation.citation_extractor import CitationExtractor
from backend.rag.generation.citation_validator import CitationValidator
from backend.rag.generation.response_builder import ResponseBuilder


class CitationService:
    """Resolve generated [SOURCE n] markers only against retrieved evidence."""

    def __init__(self):
        self.extractor = CitationExtractor()
        self.validator = CitationValidator()
        self.builder = ResponseBuilder()

    def build_response(self, answer: str, results):
        citation_ids = self.extractor.extract(answer)
        valid_ids = self.validator.validate(citation_ids, len(results))
        # Invalid source labels are removed rather than displayed as if verified.
        sanitized_answer = self.validator.remove_invalid(answer, len(results))
        response = self.builder.build(
            answer=sanitized_answer,
            results=results,
            citation_ids=valid_ids,
        )
        return response

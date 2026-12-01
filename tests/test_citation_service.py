from types import SimpleNamespace

from backend.rag.generation.citation_service import CitationService


def test_citation_service_returns_only_retrieved_sources():
    results = [
        SimpleNamespace(
            chunk_id="doc-a_page-2_0",
            content="Evidence from page two.",
            score=0.91,
            metadata={"source": "paper-a.pdf", "page": "2"},
        ),
        SimpleNamespace(
            chunk_id="doc-b_page-4_0",
            content="Evidence from page four.",
            score=0.82,
            metadata={"source": "paper-b.pdf", "page": "4"},
        ),
    ]

    response = CitationService().build_response(
        "First claim [SOURCE 1, SOURCE 8]. Second claim [SOURCE 2].",
        results,
    )

    assert "[SOURCE 1]" in response.answer
    assert "[SOURCE 2]" in response.answer
    assert "[SOURCE 8]" not in response.answer
    assert len(response.citations) == 2
    assert response.citations[0].source_id == 1
    assert response.citations[0].source == "paper-a.pdf"
    assert response.citations[0].page == "2"
    assert "Evidence from page two" in response.citations[0].excerpt

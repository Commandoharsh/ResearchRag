from dataclasses import dataclass, field


@dataclass
class Citation:
    source: str
    page: str
    chunk_id: str
    source_id: int = 0
    excerpt: str = ""
    score: float = 0.0


@dataclass
class RAGResponse:
    answer: str
    citations: list[Citation] = field(default_factory=list)

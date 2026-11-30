from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class MessageRecord:
    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime
    citations: list[dict] = field(default_factory=list)

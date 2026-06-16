from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class RawItem:
    source_slug: str
    external_id: str
    url: str
    title: str
    published_at: datetime | None = None
    summary: str | None = None
    content: str | None = None
    raw_meta: dict = field(default_factory=dict)

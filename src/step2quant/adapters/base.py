from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class RawArticle:
    external_id: str
    url: str
    title: str
    published_at: datetime | None = None
    raw_meta: dict = field(default_factory=dict)


@dataclass
class SourceState:
    etag: str | None = None
    last_modified: str | None = None
    last_run_at: datetime | None = None


class NeedsBrowser(Exception):
    """Fetcher signals that this URL should be retried via a real browser."""


class RateLimited(Exception):
    def __init__(self, retry_after: float | None = None):
        super().__init__(f"rate limited, retry_after={retry_after}")
        self.retry_after = retry_after


class SourceAdapter(Protocol):
    """Contract for source adapters. Implementations live in adapters/*.py."""
    name: str

    def fetch(self, state: SourceState) -> Iterable[RawArticle]: ...

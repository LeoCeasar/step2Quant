from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from step2quant.research.providers._documents import SearchBackedDocumentProvider
from step2quant.research.providers.web_search import SearchClient


class OfficialFilingsProvider(SearchBackedDocumentProvider):
    def __init__(
        self,
        *,
        client: SearchClient,
        now: Callable[[], datetime] | None = None,
        limit: int = 5,
    ) -> None:
        super().__init__(
            client=client,
            source_type="official_filing",
            query_suffix="official filing annual report sec hkex exchange filing",
            missing_date_label="missing filing date",
            now=now,
            limit=limit,
        )

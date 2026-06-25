from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from step2quant.research.providers._documents import SearchBackedDocumentProvider
from step2quant.research.providers.web_search import SearchClient


class InvestorRelationsProvider(SearchBackedDocumentProvider):
    def __init__(
        self,
        *,
        client: SearchClient,
        now: Callable[[], datetime] | None = None,
        limit: int = 5,
    ) -> None:
        super().__init__(
            client=client,
            source_type="investor_relations",
            query_suffix="investor relations earnings release presentation transcript",
            missing_date_label="missing investor relations date",
            now=now,
            limit=limit,
        )

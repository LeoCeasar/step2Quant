from __future__ import annotations

import contextlib
import json
from collections.abc import Iterable
from datetime import datetime

from .base import RawArticle, SourceState


class SsrnAdapter:
    name = "ssrn"
    BASE = "https://papers.ssrn.com/sol3/JELJOUR_Results.cfm"

    def __init__(self, network_id: int, max_per_run: int = 30, **_):
        self.network_id = network_id
        self.max_per_run = max_per_run

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        data = json.loads(body)
        out: list[RawArticle] = []
        for p in (data.get("papers") or [])[: self.max_per_run]:
            authors = [
                f"{a.get('first_name', '').strip()} {a.get('last_name', '').strip()}".strip()
                for a in p.get("authors", [])
            ]
            raw_meta: dict = {}
            if authors:
                raw_meta["authors"] = authors
            if p.get("abstract"):
                raw_meta["abstract"] = p["abstract"]

            published = None
            if p.get("publication_date"):
                with contextlib.suppress(ValueError):
                    published = datetime.fromisoformat(
                        p["publication_date"].replace("Z", "+00:00")
                    )

            out.append(
                RawArticle(
                    external_id=f"ssrn-{p['abstract_id']}",
                    url=p["url"],
                    title=p["title"],
                    published_at=published,
                    raw_meta=raw_meta,
                )
            )
        return out

    def build_url(self) -> str:
        return f"{self.BASE}?network_id={self.network_id}&format=json"

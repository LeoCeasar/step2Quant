"""
Health check — runs weekly via launchd. A source is considered healthy if it can
fetch at least one item now, OR the collector has ingested articles from it
recently. The DB cross-check avoids false alarms from transient proxy hiccups on
sources the daily collector is demonstrably still pulling; a real failure here
(no live fetch AND no recent ingestion) means the source moved or broke.
"""
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from step2quant.adapters import build_adapter
from step2quant.adapters.base import SourceState
from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.core.models import Article, Source
from step2quant.core.source_loader import load_sources_from_yaml
from step2quant.fetching.browser import BrowserFetcher
from step2quant.fetching.client import FetchClient
from step2quant.pipeline.collector import fetch_source_items

SOURCES = [
    d for d in load_sources_from_yaml(Path("config/sources.yaml"))
    if d.enabled
]
# Fetch through the same proxy the collector uses, otherwise sources that require
# the proxy (most international ones) spuriously fail the liveness check.
PROXY = load_settings().fetch.https_proxy or None
RECENT_DAYS = 7


def recent_article_count(session: Session, slug: str, *, days: int = RECENT_DAYS) -> int:
    """Count articles ingested from a source within the last ``days``."""
    cutoff = datetime.now(UTC) - timedelta(days=days)
    return session.scalar(
        select(func.count(Article.id))
        .join(Source, Source.id == Article.source_id)
        .where(Source.slug == slug, Article.fetched_at >= cutoff)
    ) or 0


@pytest.mark.health
@pytest.mark.parametrize("source_def", SOURCES, ids=[s.slug for s in SOURCES])
def test_source_yields_articles(source_def):
    params = dict(source_def.params or {})
    if source_def.url and "url" not in params:
        params["url"] = source_def.url
    adapter = build_adapter(source_def.adapter, **params)
    http = FetchClient(min_delay=0, max_delay=0, proxy=PROXY)
    browser = BrowserFetcher(proxy=PROXY)
    fetch_error: Exception | None = None
    try:
        items = fetch_source_items(
            http, browser, adapter, SourceState(),
            prefers_browser=False,
        )
    except Exception as exc:  # noqa: BLE001 - liveness probe: any error -> fall back to DB
        items = []
        fetch_error = exc
    finally:
        http.close()
        browser.close()

    if len(items) > 0:
        return

    # Live fetch produced nothing — only a real failure if the collector also
    # hasn't ingested anything from this source recently.
    with Session(create_engine_from_url(load_settings().db_url)) as session:
        recent = recent_article_count(session, source_def.slug)
    assert recent > 0, (
        f"{source_def.slug}: live fetch returned 0 items "
        f"(error: {fetch_error}) and no articles ingested in last {RECENT_DAYS}d"
    )

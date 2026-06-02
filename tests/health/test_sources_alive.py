"""
Health check — runs weekly via launchd. Each enabled source must produce at least
one item. A failure here means the source changed structure or moved.
"""
from pathlib import Path

import pytest

from step2quant.adapters import build_adapter
from step2quant.adapters.base import SourceState
from step2quant.core.source_loader import load_sources_from_yaml
from step2quant.fetching.browser import BrowserFetcher
from step2quant.fetching.client import FetchClient
from step2quant.pipeline.collector import dispatch_fetch_for_source

SOURCES = [
    d for d in load_sources_from_yaml(Path("config/sources.yaml"))
    if d.enabled
]


@pytest.mark.health
@pytest.mark.parametrize("source_def", SOURCES, ids=[s.slug for s in SOURCES])
def test_source_yields_articles(source_def):
    params = dict(source_def.params or {})
    if source_def.url and "url" not in params:
        params["url"] = source_def.url
    adapter = build_adapter(source_def.adapter, **params)
    http = FetchClient(min_delay=0, max_delay=0)
    browser = BrowserFetcher()
    try:
        items = list(dispatch_fetch_for_source(
            http, browser, adapter, SourceState(),
            prefers_browser=False,
        ))
        assert len(items) > 0, f"{source_def.slug} returned 0 items"
    finally:
        http.close()
        browser.close()

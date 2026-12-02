from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import click
import structlog
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError

from step2quant.adapters import (
    HtmlListAdapter,
    PlaywrightHtmlAdapter,
    RssAdapter,
    SsrnAdapter,
    build_adapter,
)
from step2quant.adapters.base import NeedsBrowser, RawArticle, SourceAdapter, SourceState
from step2quant.core.db import session_scope
from step2quant.core.models import Article, Source
from step2quant.core.source_loader import load_sources_from_yaml
from step2quant.fetching.browser import BrowserFetcher
from step2quant.fetching.client import FetchClient, FetchResult


def sync_sources_from_yaml(engine: Engine, yaml_path: Path) -> None:
    """Upsert sources defined in YAML into the DB. Does not delete sources removed
    from YAML (they can be disabled instead)."""
    defs = load_sources_from_yaml(yaml_path)
    with session_scope(engine) as s:
        for d in defs:
            existing = s.query(Source).filter_by(slug=d.slug).one_or_none()
            if existing is None:
                s.add(Source(
                    slug=d.slug, name=d.name, adapter=d.adapter,
                    enabled=d.enabled,
                    source_type=d.source_type,
                    region=d.region,
                    asset_scope=d.asset_scope,
                    reliability_weight=d.reliability_weight,
                    legal_mode=d.legal_mode,
                    priority=d.priority,
                    poll_interval_minutes=d.poll_interval_minutes,
                ))
            else:
                existing.name = d.name
                existing.adapter = d.adapter
                existing.enabled = d.enabled
                existing.source_type = d.source_type
                existing.region = d.region
                existing.asset_scope = d.asset_scope
                existing.reliability_weight = d.reliability_weight
                existing.legal_mode = d.legal_mode
                existing.priority = d.priority
                existing.poll_interval_minutes = d.poll_interval_minutes


log = structlog.get_logger()


def collect_one_source(
    engine: Engine,
    source_id: uuid.UUID,
    adapter: SourceAdapter,
    state: SourceState | None = None,
) -> int:
    """Fetch articles from `adapter`, insert dedupe'd into DB, update source status.

    Returns count of new articles inserted. Caller catches exceptions for failure tracking.
    """
    state = state or SourceState()
    new_count = 0
    items: Iterable[RawArticle] = adapter.fetch(state)
    with session_scope(engine) as s:
        for item in items:
            try:
                with s.begin_nested():
                    s.add(Article(
                        source_id=source_id,
                        external_id=item.external_id,
                        url=item.url,
                        title=item.title,
                        published_at=item.published_at,
                        raw_meta=item.raw_meta,
                    ))
                new_count += 1
            except IntegrityError:
                pass  # duplicate (source_id, external_id) — silently ignore
        src = s.get(Source, source_id)
        src.last_run_at = datetime.now(UTC)
        src.last_success_at = datetime.now(UTC)
        src.consecutive_failures = 0
        src.last_error = None
    log.info("source.fetched", source_id=str(source_id), new=new_count)
    return new_count


AUTO_DISABLE_THRESHOLD = 7


def collect_one_source_safe(
    engine: Engine,
    source_id: uuid.UUID,
    adapter: SourceAdapter,
    state: SourceState | None = None,
) -> int:
    """Wrap collect_one_source with structured failure tracking. Never raises."""
    try:
        return collect_one_source(engine, source_id, adapter, state)
    except Exception as exc:
        with session_scope(engine) as s:
            src = s.get(Source, source_id)
            if src is not None:
                src.consecutive_failures = (src.consecutive_failures or 0) + 1
                src.last_run_at = datetime.now(UTC)
                src.last_error = f"{type(exc).__name__}: {exc}"[:1000]
                if src.consecutive_failures >= AUTO_DISABLE_THRESHOLD:
                    src.enabled = False
                    log.warning(
                        "source.auto_disabled",
                        source_id=str(source_id),
                        consecutive_failures=src.consecutive_failures,
                    )
        log.warning(
            "source.failed",
            source_id=str(source_id),
            error=f"{type(exc).__name__}: {exc}",
        )
        return 0


def _adapter_target_url(adapter) -> str:
    """The URL each adapter wants to fetch — SSRN uses build_url(), others use .url."""
    if isinstance(adapter, SsrnAdapter):
        return adapter.build_url()
    if isinstance(adapter, RssAdapter | HtmlListAdapter):
        return adapter.url
    raise TypeError(f"unsupported adapter type: {type(adapter).__name__}")


def dispatch_fetch_for_source(
    http: FetchClient,
    browser: BrowserFetcher,
    adapter,
    state: SourceState,
    *,
    prefers_browser: bool,
) -> Iterable[RawArticle]:
    """Choose fetcher based on adapter type and prefers_browser flag,
    then hand body to adapter.parse(). When 304, returns empty iter.

    SsrnAdapter is excluded from the browser path because it is a JSON API —
    fetching JSON via a headless browser returns HTML-wrapped content that
    won't parse, and SSRN's URL accessor is build_url() not .url.
    """
    use_browser = isinstance(adapter, PlaywrightHtmlAdapter) or (
        prefers_browser and not isinstance(adapter, SsrnAdapter)
    )
    if use_browser:
        html = browser.get(adapter.url, wait_for=getattr(adapter, "wait_for", None))
        return adapter.parse(html.encode("utf-8"))

    url = _adapter_target_url(adapter)
    result: FetchResult = http.get(url, state=state)
    if result.status == "not_modified":
        return iter([])
    # Persist conditional-fetch metadata back to state for the caller
    state.etag = result.etag or state.etag
    state.last_modified = result.last_modified or state.last_modified
    return adapter.parse(result.body)


def fetch_source_items(
    http: FetchClient,
    browser: BrowserFetcher,
    adapter,
    state: SourceState,
    *,
    prefers_browser: bool,
) -> list[RawArticle]:
    """Fetch a source's items, upgrading to the browser on ``NeedsBrowser``.

    This is the DB-free fetch kernel: try the configured fetch path, and if the
    adapter signals it needs JS rendering, retry through the headless browser.
    The collector wraps this with persistence/failure bookkeeping; the weekly
    health check reuses it so it measures the same capability the collector has.
    """
    try:
        return list(
            dispatch_fetch_for_source(
                http, browser, adapter, state, prefers_browser=prefers_browser
            )
        )
    except NeedsBrowser:
        return list(
            dispatch_fetch_for_source(http, browser, adapter, state, prefers_browser=True)
        )


def run_collector(engine: Engine, sources_yaml: Path | None = None) -> None:
    """Top-level entry: iterate all enabled sources, dispatch, persist."""
    if sources_yaml is not None:
        sync_sources_from_yaml(engine, sources_yaml)

    settings = _safe_settings()
    http = FetchClient(
        min_delay=settings.fetch.min_delay,
        max_delay=settings.fetch.max_delay,
        timeout=settings.fetch.request_timeout,
        retry_attempts=settings.fetch.retry_attempts,
        proxy=settings.fetch.https_proxy or None,
    )
    browser = BrowserFetcher(proxy=settings.fetch.https_proxy or None)
    try:
        with session_scope(engine) as s:
            enabled = (
                s.query(Source)
                 .filter(Source.enabled.is_(True))
                 .order_by(Source.slug)
                 .all()
            )
            sources_to_run = [
                (src.id, src.slug, src.adapter, src.prefers_browser,
                 SourceState(etag=src.etag, last_modified=src.last_modified,
                             last_run_at=src.last_run_at))
                for src in enabled
            ]
        param_map = _load_params_from_yaml() if _has_yaml() else {}

        for sid, slug, adapter_name, prefers_browser, state in sources_to_run:
            params = param_map.get(slug, {})
            adapter = build_adapter(adapter_name, **params)
            _collect_with_browser_upgrade(engine, sid, http, browser, adapter,
                                          state, prefers_browser)
    finally:
        http.close()
        browser.close()


def _record_source_failure(engine, source_id, exc):
    with session_scope(engine) as s:
        src = s.get(Source, source_id)
        src.consecutive_failures = (src.consecutive_failures or 0) + 1
        src.last_run_at = datetime.now(UTC)
        src.last_error = f"{type(exc).__name__}: {exc}"[:1000]
        if src.consecutive_failures >= AUTO_DISABLE_THRESHOLD:
            src.enabled = False
    log.warning("source.failed", source_id=str(source_id), error=str(exc))


def _collect_with_browser_upgrade(engine, source_id, http, browser, adapter, state,
                                  prefers_browser):
    try:
        items = list(dispatch_fetch_for_source(http, browser, adapter, state,
                                               prefers_browser=prefers_browser))
        _persist(engine, source_id, items, state)
        return
    except NeedsBrowser:
        pass  # fall through to browser retry below
    except Exception as exc:
        _record_source_failure(engine, source_id, exc)
        return

    # Browser upgrade path
    log.info("source.upgrading_to_browser", source_id=str(source_id))
    with session_scope(engine) as s:
        src = s.get(Source, source_id)
        src.prefers_browser = True
    try:
        items = list(dispatch_fetch_for_source(http, browser, adapter, state,
                                               prefers_browser=True))
        _persist(engine, source_id, items, state)
    except Exception as exc:
        _record_source_failure(engine, source_id, exc)


def _persist(engine, source_id, items, state):
    new_count = 0
    with session_scope(engine) as s:
        for item in items:
            try:
                with s.begin_nested():
                    s.add(Article(
                        source_id=source_id,
                        external_id=item.external_id, url=item.url, title=item.title,
                        published_at=item.published_at, raw_meta=item.raw_meta,
                    ))
                new_count += 1
            except IntegrityError:
                pass
        src = s.get(Source, source_id)
        src.last_run_at = datetime.now(UTC)
        src.last_success_at = datetime.now(UTC)
        src.consecutive_failures = 0
        src.last_error = None
        if state.etag:
            src.etag = state.etag
        if state.last_modified:
            src.last_modified = state.last_modified
    log.info("source.persisted", source_id=str(source_id), new=new_count)


def _safe_settings():
    try:
        from step2quant.core.config import load_settings
        return load_settings()
    except Exception:
        from step2quant.core.config import FetchSettings, Settings
        return Settings(fetch=FetchSettings(min_delay=0, max_delay=0))


def _has_yaml() -> bool:
    return Path("config/sources.yaml").exists()


def _load_params_from_yaml() -> dict:
    if not _has_yaml():
        return {}
    out = {}
    for d in load_sources_from_yaml(Path("config/sources.yaml")):
        params = dict(d.params or {})
        if d.url and "url" not in params:
            params["url"] = d.url
        out[d.slug] = params
    return out


@click.command()
@click.option("--sources", type=click.Path(exists=True, path_type=Path),
              default=Path("config/sources.yaml"))
@click.option("--db-url", envvar="STEP2QUANT_DB_URL", default=None,
              help="Postgres URL. If unset, falls back to settings.db_url "
                   "(which reads STEP2QUANT_DB_URL from config/secrets.env).")
def main(sources: Path, db_url: str | None) -> None:
    from step2quant.core.config import load_settings
    from step2quant.core.logging import configure_logging
    configure_logging()
    from step2quant.core.db import create_engine_from_url
    resolved_db_url = db_url or load_settings().db_url
    engine = create_engine_from_url(resolved_db_url)
    run_collector(engine, sources_yaml=sources)


if __name__ == "__main__":
    main()

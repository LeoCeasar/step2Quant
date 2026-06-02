from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import structlog
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError

from step2quant.adapters.base import RawArticle, SourceAdapter, SourceState
from step2quant.core.db import session_scope
from step2quant.core.models import Article, Source
from step2quant.core.source_loader import load_sources_from_yaml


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
                ))
            else:
                existing.name = d.name
                existing.adapter = d.adapter
                existing.enabled = d.enabled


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

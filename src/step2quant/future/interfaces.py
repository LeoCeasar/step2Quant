"""
Protocols for downstream pipeline modules.

This module defines contracts only — no implementations live here.
Downstream modules (ai_processor / strategy_emitter / backtester / reporter)
implement these Protocols. Grep this file to discover all reserved hook points.

See ../future/README.md for the integration model.
"""
from __future__ import annotations

from typing import Protocol
from uuid import UUID


class AiResult(Protocol):
    """
    Module 2 output — consumed by Module 3 and persisted in articles.raw_meta or
    strategies.spec.
    """
    summary: str
    topics: list[str]
    sentiment: float
    candidate_strategy_signals: list[dict]


class ArticleProcessor(Protocol):
    """Module 2 — AI analysis."""
    def process(self, article_id: UUID) -> AiResult | None: ...


class StrategyEmitter(Protocol):
    """Module 3 — convert AI signals into a Strategy row, return its id (or None to skip)."""
    def emit(self, ai_result: AiResult) -> UUID | None: ...


class Backtester(Protocol):
    """Module 4 — run a strategy and return a Backtest row id."""
    def run(self, strategy_id: UUID) -> UUID: ...


class Reporter(Protocol):
    """Module 5 — render a report blob (PDF bytes / HTML) for a backtest."""
    def render(self, backtest_id: UUID) -> bytes: ...

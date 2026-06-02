"""
Future module — Protocols for downstream pipeline modules.

This package defines contracts for the next four modules in the pipeline:
- Module 2 (AI): ArticleProcessor
- Module 3 (Strategy): StrategyEmitter
- Module 4 (Backtest): Backtester
- Module 5 (Report): Reporter

All contracts are defined as Protocols in interfaces.py.
"""

from .interfaces import (
    AiResult,
    ArticleProcessor,
    Backtester,
    Reporter,
    StrategyEmitter,
)

__all__ = [
    "AiResult",
    "ArticleProcessor",
    "Backtester",
    "Reporter",
    "StrategyEmitter",
]

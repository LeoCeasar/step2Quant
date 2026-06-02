# Downstream Module Integration

This module (`step2quant.future`) is a documentation + contracts package. It contains
**no runtime logic** — just `Protocol` definitions for the next four modules in the
pipeline.

## Pipeline view

| Module | Entry point | Reads | Writes |
|---|---|---|---|
| 1 (this) | `pipeline.collector` | `sources.yaml` | `articles.*`, `sources.*` |
| 1 (this) | `pipeline.notifier`  | `articles WHERE digest_sent_at IS NULL` | `articles.digest_sent_at`, `digest_runs` |
| 2 (AI)   | `pipeline.ai_processor` | `articles WHERE ai_processed_at IS NULL` | `articles.ai_processed_at`, `articles.raw_meta['ai']` |
| 3 (strat)| `pipeline.strategy_emitter` | `articles WHERE strategy_id IS NULL AND ai_processed_at IS NOT NULL` | `strategies.*`, `articles.strategy_id` |
| 4 (bt)   | `pipeline.backtester` | `strategies WHERE …` | `backtests.*`, `articles.backtest_id` |
| 5 (rep)  | `pipeline.reporter`   | `backtests WHERE …` | `reports.*`, `articles.report_id` |

## Coupling rules

- `pipeline/*.py` files **must not import each other**. Shared code lives in `core/`.
- All inter-module communication is via Postgres columns.
- Adding a new module = one new file in `pipeline/` + one new launchd plist + one new config section. Do not modify earlier modules' code.

## Why Protocols?

- Static documentation: `grep -r ArticleProcessor src/` lists everything depending on the contract.
- IDE / mypy contracts: when Module 2 is implemented, mypy will catch signature drift between the spec and the implementation.
- No runtime dependency: importing `future.interfaces` is free; no module is required at import time.

# Realtime Signal Aggregation Repair Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Make signal aggregation reliably process fresh articles, avoid stale clusters, and expose verifiable runtime freshness from database through API/UI.

**Architecture:** Fix the pipeline from inside out: first make analysis and clustering idempotent so signal runs cannot crash, then prevent pending-article starvation, then make collection scheduling honor source freshness requirements, and finally adjust read-side defaults so the UI reflects recent signals. The core boundary is the existing SQLAlchemy/Postgres batch pipeline; no new queueing system, worker framework, or external scheduler is introduced in this plan.

**Tech Stack:** Python 3.12+/3.14 local venv, SQLAlchemy 2, Alembic/Postgres, Click CLI, FastAPI, pytest, launchd plist scripts, Docker Compose.

---

## Current Evidence

- Docker Compose starts only `postgres`, `mailpit`, and `web` by default. `collector`, `summarizer`, and `signals` are one-shot services behind the `pipeline` profile.
- `launchctl list` currently shows no loaded `com.step2quant.*` jobs.
- Database observed on 2026-06-24:
  - `articles`: 3198
  - `article_analyses`: 25
  - `news_clusters`: 18
  - latest article fetched at `2026-06-23 22:06 UTC`
  - latest cluster last seen at `2026-06-21 20:30 UTC`
  - 3173 articles have no analysis; 168 pending articles were fetched within the last 24 hours.
- Recent `signals` runs failed with:
  - `'str' object has no attribute 'get'`
  - repeated `news_clusters_cluster_key_key` unique violations for `personal_finance:none:ebc62429b2b834c1`

## Repair Boundaries

### In Scope

- Make AI response parsing defensive for malformed optional fields.
- Make cluster rebuilding idempotent and safe to rerun.
- Prevent low-score pending articles from permanently blocking newer or older analyzable articles.
- Improve signal pipeline transaction handling so failed runs are recorded accurately.
- Make collector source selection respect `poll_interval_minutes`.
- Add runtime freshness diagnostics and tests proving the pipeline processes current data.
- Adjust signal list query defaults to support recency-aware views.
- Update launchd scripts only as necessary for collector/signals scheduling.

### Out of Scope

- Replacing launchd with Celery, cron, Kafka, Redis Queue, or another scheduler.
- Rewriting the AI scoring model or prompt strategy beyond strict schema validation.
- Building a full source-quality ranking system.
- Replacing the web frontend.
- Changing the database engine or adding non-Postgres dependencies.
- Reprocessing the entire historical corpus with new semantics except via explicit manual backfill command.

### Safety Constraints

- Do not delete articles, analyses, clusters, or source records in migrations.
- Existing user data must remain readable.
- Every production behavior change needs a failing test first.
- Runtime jobs must be safe to rerun.
- Manual backfill must be opt-in.

---

## Phase 1: Stop Signal Pipeline Crashes

### Task 1: Validate and Normalize `asset_links`

**Files:**
- Modify: `src/step2quant/signals/ai.py:250-274`
- Modify: `src/step2quant/signals/ai.py:400-415`
- Test: `tests/signals/test_ai_analysis.py`

**Behavior:**
- Missing `asset_links` becomes `[]`.
- Non-list `asset_links` becomes `[]` or raises `AIAnalysisError`; choose `[]` for provider tolerance.
- List items that are not dicts are ignored.
- Dict items missing `symbol` or `market` are ignored.
- Valid dict items are preserved.

**Step 1: Write failing tests**

Add tests:

```python
def test_parse_article_analysis_response_ignores_non_dict_asset_links():
    response = _ai_response()
    response["asset_links"] = ["BTC", {"symbol": "BTC", "market": "CRYPTO"}]

    parsed = parse_article_analysis_response(response)

    assert parsed["asset_links"] == [{"symbol": "BTC", "market": "CRYPTO"}]


def test_ai_analysis_ignores_invalid_asset_link_items(session):
    article, _source = _seed_article(session)
    response = _ai_response()
    response["asset_links"] = [
        "BTC",
        {"symbol": "", "market": "CRYPTO"},
        {"symbol": "BTC", "market": "CRYPTO", "confidence": 0.8},
    ]
    client = FakeClient(response)

    count = analyze_pending_articles(session, client, min_heuristic_score=0, limit=10)
    session.commit()

    links = session.query(ArticleAssetLink).filter_by(article_id=article.id).all()
    assert count == 1
    assert len(links) == 1
    assert links[0].symbol == "BTC"
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_ai_analysis.py::test_parse_article_analysis_response_ignores_non_dict_asset_links tests/signals/test_ai_analysis.py::test_ai_analysis_ignores_invalid_asset_link_items -v
```

Expected: FAIL with `AttributeError: 'str' object has no attribute 'get'` or assertion failure showing invalid links were not normalized.

**Step 3: Implement minimal code**

Add a private normalizer in `ai.py`:

```python
def _normalize_asset_links(value) -> list[dict]:
    if not isinstance(value, list):
        return []
    normalized = []
    for item in value:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol", "")).strip()
        market = str(item.get("market", "")).strip()
        if not symbol or not market:
            continue
        normalized.append(item)
    return normalized
```

Use it in `parse_article_analysis_response()`:

```python
data["asset_links"] = _normalize_asset_links(data.get("asset_links"))
```

Keep `_persist_article_asset_links()` defensive too:

```python
for link in _normalize_asset_links(asset_links):
    ...
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_ai_analysis.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/ai.py tests/signals/test_ai_analysis.py
git commit -m "fix(signals): tolerate malformed AI asset links"
```

---

### Task 2: Make Cluster Assignment Idempotent for Existing `cluster_key`

**Files:**
- Modify: `src/step2quant/signals/aggregation.py:28-63`
- Test: `tests/signals/test_aggregation.py`

**Behavior:**
- Re-running `assign_article_to_cluster()` for the same article must not insert a duplicate cluster.
- If `_find_matching_cluster()` returns none but the computed `cluster_key` already exists, reuse that cluster.
- Articles with no ticker and no asset class can still attach to an existing exact-key cluster.

**Step 1: Write failing test**

Add:

```python
def test_rebuild_clusters_is_idempotent_for_articles_without_assets(session):
    source = Source(slug="personal", name="Personal Finance", adapter="rss")
    session.add(source)
    session.flush()
    article = _add_article(
        session,
        source,
        external_id="personal-1",
        title="My mother is co-owner of my grandmother's bank account",
        title_zh="我母亲是我已故祖母银行账户的共有人",
        score=2,
        reliability=5,
        published_at=datetime(2026, 6, 21, 16, 59, tzinfo=UTC),
        ticker="",
    )
    analysis = session.scalars(
        select(ArticleAnalysis).where(ArticleAnalysis.article_id == article.id)
    ).one()
    analysis.tickers = []
    analysis.asset_classes = []
    session.flush()

    first = rebuild_clusters(session)
    second = rebuild_clusters(session)
    session.commit()

    assert first == 1
    assert second == 0
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_aggregation.py::test_rebuild_clusters_is_idempotent_for_articles_without_assets -v
```

Expected: FAIL with unique constraint violation or second rebuild creating/attempting a duplicate.

**Step 3: Implement minimal code**

In `assign_article_to_cluster()` compute the key once:

```python
cluster_key = cluster_candidate_key(
    _analysis_title(article, analysis),
    article.published_at,
    analysis.category,
    analysis.tickers,
)
cluster = _find_matching_cluster(s, article, analysis)
if cluster is None:
    cluster = s.scalars(
        select(NewsCluster).where(NewsCluster.cluster_key == cluster_key)
    ).first()
```

Use `cluster_key=cluster_key` when creating a new cluster.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_aggregation.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/aggregation.py tests/signals/test_aggregation.py
git commit -m "fix(signals): make cluster assignment idempotent"
```

---

### Task 3: Allow Empty Asset/Ticker Clusters to Match by Title Similarity

**Files:**
- Modify: `src/step2quant/signals/aggregation.py:137-168`
- Test: `tests/signals/test_aggregation.py`

**Behavior:**
- If both article and cluster have no tickers/assets, use title similarity and category/time window to match.
- If either side has tickers/assets, keep requiring overlap to avoid unrelated market stories merging.

**Step 1: Write failing test**

Add:

```python
def test_empty_asset_articles_match_existing_cluster_by_title(session):
    source = Source(slug="personal", name="Personal Finance", adapter="rss")
    session.add(source)
    session.flush()
    a1 = _add_article(
        session,
        source,
        external_id="a1",
        title="My mother is co-owner of my grandmother's bank account",
        title_zh="我母亲是我已故祖母银行账户的共有人",
        score=2,
        reliability=5,
        published_at=datetime(2026, 6, 21, 16, 59, tzinfo=UTC),
        ticker="",
    )
    a2 = _add_article(
        session,
        source,
        external_id="a2",
        title="My mother is co owner of my grandmother bank account",
        title_zh="我母亲是我已故祖母银行账户的共有人",
        score=2,
        reliability=5,
        published_at=datetime(2026, 6, 21, 17, 10, tzinfo=UTC),
        ticker="",
    )
    for article in (a1, a2):
        analysis = session.scalars(
            select(ArticleAnalysis).where(ArticleAnalysis.article_id == article.id)
        ).one()
        analysis.tickers = []
        analysis.asset_classes = []
    session.flush()

    clusters_created = rebuild_clusters(session)
    session.commit()

    assert clusters_created == 1
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_aggregation.py::test_empty_asset_articles_match_existing_cluster_by_title -v
```

Expected: FAIL because two clusters are created or duplicate key occurs.

**Step 3: Implement minimal code**

Add helper:

```python
def _has_market_tags(tickers: set, assets: set) -> bool:
    return bool(tickers or assets)
```

Change `_find_matching_cluster()`:

```python
cluster_tickers = set(cluster.tickers)
cluster_assets = set(cluster.asset_classes)
if _has_market_tags(article_tickers, article_assets) or _has_market_tags(cluster_tickers, cluster_assets):
    if not _overlaps(article_tickers, cluster_tickers) and not _overlaps(article_assets, cluster_assets):
        continue
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_aggregation.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/aggregation.py tests/signals/test_aggregation.py
git commit -m "fix(signals): match untagged clusters by title"
```

---

### Task 4: Record Failed Pipeline Runs Without Masking Root Errors

**Files:**
- Modify: `src/step2quant/signals/cli.py:76-124`
- Test: `tests/signals/test_cli.py`

**Behavior:**
- If scoring/analysis/clustering fails after a flush error, the CLI returns the original failure message.
- `PipelineRun` failure status is persisted in a clean transaction.
- Do not attempt to commit a poisoned SQLAlchemy session.

**Step 1: Write failing test**

Add an integration-style test with real Postgres session or a fake session that raises on commit after an inner failure. Prefer real Postgres:

```python
def test_run_pipeline_records_failure_after_cluster_exception(monkeypatch, postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    engine = create_engine(url)
    Base.metadata.create_all(engine)

    monkeypatch.setattr(cli, "load_settings", lambda: Settings(
        db_url=url,
        ai=AISettings(enabled=True, model="gpt-test", api_key="sk-test"),
    ))
    monkeypatch.setattr(cli, "_configured_ai_client", lambda _settings: object())
    monkeypatch.setattr(cli, "score_pending_articles", lambda _s, limit: 0)
    monkeypatch.setattr(cli, "analyze_pending_articles", lambda _s, _client, **_kwargs: 0)
    monkeypatch.setattr(cli, "rebuild_clusters", lambda _s, since=None: (_ for _ in ()).throw(RuntimeError("cluster boom")))

    result = CliRunner().invoke(cli.main, ["run-pipeline"])

    assert result.exit_code != 0
    assert "cluster boom" in result.output
    with Session(engine) as s:
        run = s.scalars(select(PipelineRun)).one()
        assert run.status == "failed"
        assert run.error == "cluster boom"
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py::test_run_pipeline_records_failure_after_cluster_exception -v
```

Expected: FAIL if failure record is not persisted or the wrong exception masks the original.

**Step 3: Implement minimal code**

Refactor `run_pipeline()`:

- Create `PipelineRun` in a short transaction and keep `run_id`.
- Run pipeline in a second transaction.
- On exception, rollback by leaving `session_scope`.
- Open a fresh transaction to update `PipelineRun.status="failed"` and `error=str(exc)`.
- Re-raise `click.ClickException(str(exc))`.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/cli.py tests/signals/test_cli.py
git commit -m "fix(signals): persist pipeline failures in clean transaction"
```

---

## Phase 2: Prevent Pending Queue Starvation

### Task 5: Add Analysis Skip State Columns

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/011_article_analysis_skip_state.py`
- Test: `tests/test_models_ai_summary.py` or new `tests/test_models_analysis_state.py`

**Schema:**
- Add nullable `Article.ai_skipped_at: datetime | None`
- Add nullable `Article.ai_skip_reason: str | None`
- Add index for pending analysis:
  - articles where `ai_processed_at IS NULL AND ai_skipped_at IS NULL`

**Step 1: Write failing model test**

```python
def test_article_has_ai_skip_state(postgresql):
    # create schema with Base.metadata.create_all
    # insert article with ai_skipped_at and ai_skip_reason
    # read it back and assert values
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/test_models_analysis_state.py -v
```

Expected: FAIL because columns do not exist on model.

**Step 3: Implement model and migration**

Migration:

```python
op.add_column("articles", sa.Column("ai_skipped_at", sa.DateTime(timezone=True), nullable=True))
op.add_column("articles", sa.Column("ai_skip_reason", sa.Text(), nullable=True))
op.create_index(
    "ix_articles_ai_analysis_pending",
    "articles",
    ["ai_processed_at", "ai_skipped_at", "published_at", "fetched_at"],
    postgresql_where=sa.text("ai_processed_at IS NULL AND ai_skipped_at IS NULL"),
)
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/test_models_analysis_state.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/011_article_analysis_skip_state.py tests/test_models_analysis_state.py
git commit -m "feat(signals): add AI analysis skip state"
```

---

### Task 6: Mark Low-Heuristic Articles as Skipped

**Files:**
- Modify: `src/step2quant/signals/ai.py:308-397`
- Modify: `src/step2quant/signals/scoring.py:79-101`
- Test: `tests/signals/test_ai_analysis.py`

**Behavior:**
- `analyze_pending_articles()` excludes articles already processed or skipped.
- If heuristic score is below threshold, set:
  - `article.ai_skipped_at = now`
  - `article.ai_skip_reason = "heuristic_below_threshold:<score>"`
- Return count remains number of AI-analyzed articles, not skipped articles.
- Add separate telemetry later if needed; not in this task.

**Step 1: Write failing tests**

```python
def test_low_heuristic_articles_are_marked_skipped(session):
    article, _source = _seed_article(session, title="Weekly commentary")
    client = FakeClient(_ai_response())

    count = analyze_pending_articles(session, client, min_heuristic_score=9, limit=10)
    session.commit()

    assert count == 0
    assert client.calls == 0
    assert article.ai_skipped_at is not None
    assert article.ai_skip_reason.startswith("heuristic_below_threshold:")


def test_skipped_articles_do_not_block_later_analysis(session):
    low, _ = _seed_article(session, title="Weekly commentary")
    high, _ = _seed_article(session, title="SEC approves Bitcoin ETF")
    client = FakeClient(_ai_response())

    first = analyze_pending_articles(session, client, min_heuristic_score=9, limit=1)
    second = analyze_pending_articles(session, client, min_heuristic_score=0, limit=10)
    session.commit()

    assert first == 0
    assert second == 1
    assert low.ai_skipped_at is not None
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_ai_analysis.py::test_low_heuristic_articles_are_marked_skipped tests/signals/test_ai_analysis.py::test_skipped_articles_do_not_block_later_analysis -v
```

Expected: FAIL because skip state is absent/not used.

**Step 3: Implement minimal code**

Update pending query:

```python
.where(ArticleAnalysis.id.is_(None))
.where(Article.ai_processed_at.is_(None))
.where(Article.ai_skipped_at.is_(None))
```

On low score:

```python
article.ai_skipped_at = datetime.now(UTC)
article.ai_skip_reason = f"heuristic_below_threshold:{heuristic_score}"
continue
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_ai_analysis.py tests/signals/test_scoring.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/ai.py src/step2quant/signals/scoring.py tests/signals/test_ai_analysis.py
git commit -m "fix(signals): skip low score articles without starving queue"
```

---

### Task 7: Add Manual Retry for Skipped Articles

**Files:**
- Modify: `src/step2quant/signals/cli.py`
- Test: `tests/signals/test_cli.py`

**Behavior:**
- New command: `step2quant-signals reset-skipped --max-age-days 7 --limit 100`
- Clears `ai_skipped_at` and `ai_skip_reason` for recent skipped articles.
- Used when thresholds or scoring rules change.

**Step 1: Write failing CLI test**

```python
def test_reset_skipped_command_clears_recent_skipped_articles(...):
    ...
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py::test_reset_skipped_command_clears_recent_skipped_articles -v
```

Expected: FAIL because command does not exist.

**Step 3: Implement minimal command**

Use SQLAlchemy update/select, limited to recent fetched/published records.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/cli.py tests/signals/test_cli.py
git commit -m "feat(signals): add skipped article reset command"
```

---

## Phase 3: Make Collection Actually Fresh

### Task 8: Honor `poll_interval_minutes` in Collector

**Files:**
- Modify: `src/step2quant/pipeline/collector.py:164-196`
- Test: `tests/pipeline/test_collector_run.py`

**Behavior:**
- Collector should run a source when:
  - `last_run_at IS NULL`, or
  - `now - last_run_at >= poll_interval_minutes`.
- Still allow manual full collection with a new CLI flag:
  - `--force`
- Sort due sources by `priority DESC`, then `slug ASC`.

**Step 1: Write failing tests**

```python
def test_run_collector_skips_sources_not_due(...):
    ...

def test_run_collector_force_runs_not_due_sources(...):
    ...

def test_run_collector_orders_due_sources_by_priority(...):
    ...
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/pipeline/test_collector_run.py -v
```

Expected: FAIL because collector currently runs all enabled sources every invocation and has no `--force`.

**Step 3: Implement minimal code**

Add helper:

```python
def source_is_due(source: Source, now: datetime) -> bool:
    if source.last_run_at is None:
        return True
    return now - source.last_run_at >= timedelta(minutes=source.poll_interval_minutes)
```

Add `force: bool = False` parameter to `run_collector()`.

Change source query/build list to include due filtering.

Add Click option:

```python
@click.option("--force", is_flag=True, help="Run all enabled sources regardless of poll interval.")
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/pipeline/test_collector_run.py tests/pipeline/test_collector_dispatch.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/pipeline/collector.py tests/pipeline/test_collector_run.py
git commit -m "feat(collector): honor source poll intervals"
```

---

### Task 9: Update launchd Collector Schedule

**Files:**
- Modify: `scripts/launchd/com.step2quant.collector.plist`
- Test: `tests/test_launchd_plists.py`

**Behavior:**
- Run collector frequently enough for per-source intervals to matter.
- Recommended: `StartInterval=900` (15 minutes).
- Because Task 8 skips not-due sources, a frequent collector run does not hammer all sources.

**Step 1: Write failing test**

Add assertion:

```python
def test_collector_launchd_runs_interval_based():
    plist = ...
    assert plist["StartInterval"] <= 900
    assert "StartCalendarInterval" not in plist
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/test_launchd_plists.py::test_collector_launchd_runs_interval_based -v
```

Expected: FAIL because current plist uses daily `StartCalendarInterval`.

**Step 3: Implement plist change**

Replace:

```xml
<key>StartCalendarInterval</key>
...
```

with:

```xml
<key>StartInterval</key>
<integer>900</integer>
```

Set `RunAtLoad` to `true`.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/test_launchd_plists.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add scripts/launchd/com.step2quant.collector.plist tests/test_launchd_plists.py
git commit -m "chore(launchd): run collector frequently with source-level throttling"
```

---

## Phase 4: Make Signal Read Side Recency-Aware

### Task 10: Add Recency Filter and Sort Mode to Signal Repository/API

**Files:**
- Modify: `src/step2quant/web/repository.py:44-78`
- Modify: `src/step2quant/web/api.py`
- Modify: `src/step2quant/web/schemas.py` only if response metadata is added
- Test: `tests/web/test_signals_api.py`
- Test: `tests/web/test_repository.py`

**Behavior:**
- API supports:
  - `max_age_hours`, optional integer
  - `sort=score` current behavior
  - `sort=recent` order by `last_seen_at DESC`, then `final_signal_score DESC`
- Default should remain `score` to avoid surprise, but frontend can choose `recent`.

**Step 1: Write failing tests**

```python
def test_list_signal_clusters_filters_by_max_age_hours(...):
    ...

def test_list_signal_clusters_recent_sort_orders_by_last_seen_first(...):
    ...
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/web/test_repository.py::test_list_signal_clusters_filters_by_max_age_hours tests/web/test_repository.py::test_list_signal_clusters_recent_sort_orders_by_last_seen_first -v
```

Expected: FAIL because parameters do not exist.

**Step 3: Implement minimal code**

Add params to repository:

```python
max_age_hours: int | None,
sort: str = "score",
now: datetime | None = None,
```

Filter:

```python
if max_age_hours is not None:
    cutoff = (now or datetime.now(UTC)) - timedelta(hours=max_age_hours)
    stmt = stmt.where(NewsCluster.last_seen_at >= cutoff)
```

Sort:

```python
if sort == "recent":
    stmt = stmt.order_by(NewsCluster.last_seen_at.desc(), NewsCluster.final_signal_score.desc())
else:
    stmt = stmt.order_by(NewsCluster.final_signal_score.desc(), NewsCluster.last_seen_at.desc())
```

Validate API query with `pattern="^(score|recent)$"`.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/web/test_repository.py tests/web/test_signals_api.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/web/repository.py src/step2quant/web/api.py tests/web/test_repository.py tests/web/test_signals_api.py
git commit -m "feat(web): add recency controls for signal clusters"
```

---

### Task 11: Update Frontend Signal View to Request Recent Signals

**Files:**
- Modify: `frontend/src/views/FeedList.vue` or the actual signal view if separate
- Test: existing frontend tests if present; add `frontend/src/__tests__/...`

**Behavior:**
- Signal aggregation view should default to recent signals:
  - `sort=recent`
  - `max_age_hours=72`
- Provide a visible control or compact toggle for:
  - `Recent`
  - `Highest score`
- Do not alter the article feed behavior.

**Step 1: Write failing frontend test**

Use existing Vue test setup. Assert API call contains `sort=recent&max_age_hours=72`.

**Step 2: Verify RED**

Run:

```bash
cd frontend && npm test -- --run
```

Expected: FAIL for missing query params/control.

**Step 3: Implement minimal UI**

Update fetch URL construction only in signal list path.

**Step 4: Verify GREEN**

Run:

```bash
cd frontend && npm test -- --run
```

Expected: PASS.

**Step 5: Commit**

```bash
git add frontend/src/views/FeedList.vue frontend/src/__tests__
git commit -m "feat(frontend): default signals to recent view"
```

---

## Phase 5: Freshness Diagnostics and Operational Proof

### Task 12: Expand `step2quant-signals doctor --live`

**Files:**
- Modify: `src/step2quant/signals/cli.py:127-184`
- Test: `tests/signals/test_cli.py`

**Behavior:**
`doctor --live` should print:
- latest article fetched timestamp and age
- latest article published timestamp and age
- latest analysis timestamp and age
- latest cluster `last_seen_at` and age
- pending article count
- skipped article count
- latest failed signal run error

**Step 1: Write failing test**

Extend `test_doctor_live_reports_runtime_status()` to expect the new fields.

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py::test_doctor_live_reports_runtime_status -v
```

Expected: FAIL due to missing output.

**Step 3: Implement minimal code**

Add aggregate queries in `_live_runtime_status()`.

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/signals/test_cli.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/cli.py tests/signals/test_cli.py
git commit -m "feat(signals): report runtime freshness in doctor"
```

---

### Task 13: Add Health Test for Recent Signal Freshness

**Files:**
- Modify: `tests/health/test_recent_article_count.py`
- Create: `tests/health/test_recent_signal_freshness.py`

**Behavior:**
- Health check fails if:
  - no article fetched in the last 2 hours
  - no signal cluster updated in the last 6 hours when eligible analyzed articles exist
- Mark with `@pytest.mark.health`.

**Step 1: Write health tests**

Use real DB settings and SQLAlchemy queries. Keep thresholds configurable by env:
- `STEP2QUANT_HEALTH_MAX_ARTICLE_AGE_HOURS`
- `STEP2QUANT_HEALTH_MAX_SIGNAL_AGE_HOURS`

**Step 2: Verify RED or SKIP**

Run:

```bash
.venv/bin/pytest -m health tests/health/test_recent_signal_freshness.py -v
```

Expected locally: FAIL if the current DB is stale, or SKIP if DB unavailable.

**Step 3: Implement helper logic**

No production code required unless helpers already exist.

**Step 4: Verify**

After pipeline repair and manual run, expect PASS.

**Step 5: Commit**

```bash
git add tests/health/test_recent_signal_freshness.py tests/health/test_recent_article_count.py
git commit -m "test(health): check recent signal freshness"
```

---

## Phase 6: Backfill and Runtime Verification

### Task 14: Run Migrations and Backfill Safely

**Files:**
- No code unless migration errors occur.

**Commands:**

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m step2quant.signals.cli doctor --live
.venv/bin/python -m step2quant.pipeline.collector --sources config/sources.yaml --force
.venv/bin/python -m step2quant.signals.cli run-pipeline --limit 200
.venv/bin/python -m step2quant.signals.cli doctor --live
```

**Expected:**
- Alembic completes.
- Collector inserts or confirms recent articles.
- Signal pipeline exits 0.
- Latest cluster age decreases.
- Latest pipeline run status is `success`.

**Do not commit database state.**

---

### Task 15: Full Regression Suite

**Commands:**

```bash
.venv/bin/pytest tests/signals tests/pipeline tests/web tests/test_models.py tests/test_launchd_plists.py -v
```

If time allows:

```bash
.venv/bin/pytest -v
cd frontend && npm test -- --run
```

**Expected:**
- Targeted backend suite passes.
- Full suite either passes or has documented unrelated failures.
- Frontend suite passes if frontend dependencies are installed.

---

## Expected Repair Effects

### Immediate Effects

- `step2quant-signals run-pipeline` no longer fails on malformed `asset_links`.
- Re-running cluster rebuild does not fail on duplicate `cluster_key`.
- Failed pipeline runs record the real root error instead of `PendingRollbackError`.
- Low-score articles stop blocking the analysis queue.

### Freshness Effects

- With collector launchd installed, source polling can happen every 15 minutes while respecting each source's `poll_interval_minutes`.
- High-priority official sources with 30-60 minute intervals can update intraday.
- Signals should refresh after new eligible articles are analyzed, not remain stuck for days.

### UI/API Effects

- API can return recent signals by time window.
- Frontend can default to recent signal mode while preserving high-score mode.
- Users should stop seeing only old high-score clusters at the top.

### Operational Effects

- `doctor --live` gives a quick freshness report without ad hoc SQL.
- Health tests can catch stale article collection and stale signal aggregation.

---

## Acceptance Criteria

- `run-pipeline --limit 200` exits 0 against the local DB.
- Latest `pipeline_runs` row has `status='success'`.
- Latest `news_clusters.last_seen_at` is within 6 hours after a successful collector + signal run when eligible articles exist.
- Pending queue no longer repeatedly processes the same low-score first page.
- `tests/signals`, `tests/pipeline`, and `tests/web` targeted suites pass.
- `launchctl list | grep step2quant` shows collector and signals loaded after running `scripts/launchd/install.sh`.

---

## Rollback Plan

- Code rollback: revert commits in reverse order.
- Migration rollback:
  - Downgrade migration `011_article_analysis_skip_state` only if no code depends on skip columns.
  - Data loss risk is limited to skip metadata, not articles or analyses.
- Operational rollback:
  - Restore collector launchd to daily `StartCalendarInterval`.
  - Keep signal idempotency fixes; they are safe and should not be rolled back unless tests show regression.

---

## Execution Notes

- Use @superpowers:executing-plans for implementation.
- Use @superpowers:test-driven-development for every production behavior change.
- Use @superpowers:verification-before-completion before claiming completion.
- Make one commit per task.
- If Task 4 reveals that `session_scope` itself needs an API change, stop and isolate that as a separate small task before proceeding.

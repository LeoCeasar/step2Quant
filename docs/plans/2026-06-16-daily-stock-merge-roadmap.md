# Daily Stock Merge Roadmap Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Merge the useful real-time news capabilities from `../daily_stock_analyze` into `step2Quant` as a professional signal, classification, scoring, display, and live-ingestion workflow.

**Architecture:** Keep `step2Quant` as the primary application. Port selected `daily_stock_analyze` ideas into new `step2quant.ingest`, `step2quant.classification`, `step2quant.assets`, and expanded `step2quant.signals` modules instead of importing the adjacent project wholesale. Raw collection, AI analysis, clustering, event candidates, and confirmed market events remain separate layers.

**Tech Stack:** Python 3.12+, SQLAlchemy, Alembic, FastAPI, Pydantic, PostgreSQL JSONB, httpx, Click, Vue 3 + Vite, pytest, Vitest.

---

## Design Decisions

- `daily_stock_analyze` is treated as a reference implementation, not a runtime dependency.
- `step2Quant` owns the database schema, API, frontend, and CLI.
- RSS remains the first production ingest path; GDELT and modular providers are added behind a connector registry.
- AI classification is structured output only. Free-form model text is never the source of truth.
- Formal `MarketEvent` records require user confirmation. AI can only create `EventCandidate`.
- Social/hot-list feeds can discover topics but must not create high-confidence events without official or multi-source confirmation.

---

### Task 1: Add Connector Registry Skeleton

**Files:**
- Create: `src/step2quant/ingest/__init__.py`
- Create: `src/step2quant/ingest/connectors.py`
- Create: `src/step2quant/ingest/models.py`
- Test: `tests/ingest/test_connectors.py`

**Step 1: Write the failing test**

Create `tests/ingest/test_connectors.py`:

```python
from step2quant.ingest.connectors import ConnectorRegistry
from step2quant.ingest.models import RawItem


class DummyConnector:
    name = "dummy"

    def fetch(self, state):
        return [RawItem(source_slug="dummy", external_id="1", url="https://x/a", title="A")]


def test_connector_registry_registers_and_fetches_items():
    registry = ConnectorRegistry()
    registry.register(DummyConnector())

    items = list(registry.fetch("dummy", state={}))

    assert items[0].source_slug == "dummy"
    assert items[0].title == "A"
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m pytest tests/ingest/test_connectors.py -q
```

Expected: FAIL because `step2quant.ingest` does not exist.

**Step 3: Implement minimal registry**

Create `RawItem` as a dataclass:

```python
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class RawItem:
    source_slug: str
    external_id: str
    url: str
    title: str
    published_at: datetime | None = None
    summary: str | None = None
    content: str | None = None
    raw_meta: dict = field(default_factory=dict)
```

Create `ConnectorRegistry`:

```python
class ConnectorRegistry:
    def __init__(self):
        self._connectors = {}

    def register(self, connector):
        self._connectors[connector.name] = connector

    def fetch(self, name: str, state):
        if name not in self._connectors:
            raise KeyError(f"unknown connector: {name}")
        yield from self._connectors[name].fetch(state)
```

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/ingest/test_connectors.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/ingest tests/ingest/test_connectors.py
git commit -m "feat: add ingest connector registry"
```

---

### Task 2: Add RSS Connector Adapter For Ingest

**Files:**
- Create: `src/step2quant/ingest/rss_connector.py`
- Test: `tests/ingest/test_rss_connector.py`

**Step 1: Write the failing test**

Use existing RSS fixture `tests/fixtures/rss_seeking_alpha.xml`.

```python
from pathlib import Path

from step2quant.ingest.rss_connector import RssIngestConnector


class FakeFetcher:
    def get(self, url, headers=None):
        return 200, {}, Path("tests/fixtures/rss_seeking_alpha.xml").read_bytes()


def test_rss_ingest_connector_emits_raw_items():
    connector = RssIngestConnector(fetcher=FakeFetcher())

    items = list(connector.fetch({"source_slug": "sa", "url": "https://example.com/rss"}))

    assert items
    assert items[0].source_slug == "sa"
    assert items[0].url
    assert items[0].title
```

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/ingest/test_rss_connector.py -q
```

Expected: FAIL.

**Step 3: Implement RSS connector**

Use `feedparser`, consistent with `src/step2quant/adapters/rss.py`.

Do not replace the current collector yet. This connector exists for the future unified ingest runner.

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/ingest/test_rss_connector.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/ingest/rss_connector.py tests/ingest/test_rss_connector.py
git commit -m "feat: add RSS ingest connector"
```

---

### Task 3: Add Category Taxonomy Config

**Files:**
- Create: `config/categories.yaml`
- Create: `src/step2quant/classification/__init__.py`
- Create: `src/step2quant/classification/taxonomy.py`
- Test: `tests/classification/test_taxonomy.py`

**Step 1: Write the failing test**

```python
from pathlib import Path

from step2quant.classification.taxonomy import load_category_taxonomy


def test_load_category_taxonomy_maps_category_to_assets(tmp_path):
    path = tmp_path / "categories.yaml"
    path.write_text("""
categories:
  crypto_regulation:
    name_zh: 加密监管
    asset_scope: [crypto, us_equity]
    event_type: regulation
    regime_weight: 9
""")

    taxonomy = load_category_taxonomy(path)

    assert taxonomy["crypto_regulation"].name_zh == "加密监管"
    assert taxonomy["crypto_regulation"].asset_scope == ["crypto", "us_equity"]
    assert taxonomy["crypto_regulation"].regime_weight == 9
```

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/classification/test_taxonomy.py -q
```

Expected: FAIL.

**Step 3: Implement taxonomy loader**

Create a dataclass:

```python
@dataclass(frozen=True)
class CategoryDef:
    slug: str
    name_zh: str
    asset_scope: list[str]
    event_type: str
    regime_weight: int
    keywords: list[str]
```

Create default categories in `config/categories.yaml`:

- `crypto_regulation`
- `macro_liquidity`
- `earnings_guidance`
- `policy_industrial`
- `judicial_ruling`
- `ai_semiconductor`
- `market_structure`
- `geopolitical_risk`
- `filing_disclosure`
- `research_strategy`

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/classification/test_taxonomy.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add config/categories.yaml src/step2quant/classification tests/classification/test_taxonomy.py
git commit -m "feat: add signal category taxonomy"
```

---

### Task 4: Add Rule-Based Preclassification

**Files:**
- Create: `src/step2quant/classification/rules.py`
- Test: `tests/classification/test_rules.py`

**Step 1: Write the failing test**

```python
from step2quant.classification.rules import classify_title


def test_classify_title_detects_crypto_regulation():
    result = classify_title("SEC approves spot Bitcoin ETF")

    assert result.category == "crypto_regulation"
    assert result.confidence > 0
```

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/classification/test_rules.py -q
```

Expected: FAIL.

**Step 3: Implement minimal rules**

Use category keywords from taxonomy and simple casefold matching.

Return:

```python
@dataclass(frozen=True)
class ClassificationResult:
    category: str
    confidence: float
    matched_keywords: list[str]
```

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/classification/test_rules.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/classification/rules.py tests/classification/test_rules.py
git commit -m "feat: add rule based signal classification"
```

---

### Task 5: Add Article Asset Links Model

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/008_article_asset_links.py`
- Test: `tests/test_models.py`

**Step 1: Write the failing model test**

Add:

```python
def test_article_asset_links_persist(postgresql):
    from step2quant.core.models import ArticleAssetLink
    ...
    link = ArticleAssetLink(
        article_id=article.id,
        symbol="BTC",
        market="CRYPTO",
        asset_class="crypto",
        relationship="underlying",
        confidence=0.9,
    )
    ...
    assert loaded.symbol == "BTC"
```

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/test_models.py::test_article_asset_links_persist -q
```

Expected: FAIL.

**Step 3: Implement model**

Fields:

- `id`
- `article_id`
- `symbol`
- `market`
- `asset_class`
- `relationship`
- `direction_hint`
- `confidence`
- `source`
- `created_at`

Add unique constraint on `(article_id, symbol, market)`.

**Step 4: Add migration**

Create `008_article_asset_links.py`.

**Step 5: Run test**

```bash
.venv/bin/python -m pytest tests/test_models.py::test_article_asset_links_persist -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/008_article_asset_links.py tests/test_models.py
git commit -m "feat: add article asset links"
```

---

### Task 6: Extract Asset Links From AI Analysis

**Files:**
- Modify: `src/step2quant/signals/ai.py`
- Test: `tests/signals/test_ai_analysis.py`

**Step 1: Write failing test**

Extend fake AI response to include:

```python
"asset_links": [
  {
    "symbol": "BTC",
    "market": "CRYPTO",
    "asset_class": "crypto",
    "relationship": "underlying",
    "direction_hint": "bullish",
    "confidence": 0.9
  }
]
```

Assert `ArticleAssetLink` row is created after `analyze_pending_articles`.

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_ai_analysis.py::test_ai_analysis_creates_article_asset_links -q
```

Expected: FAIL.

**Step 3: Update structured schema**

Add `asset_links` to `ARTICLE_ANALYSIS_JSON_SCHEMA`.

Keep backward compatibility by defaulting missing `asset_links` to `[]` in parser.

**Step 4: Persist links**

After creating `ArticleAnalysis`, insert/update `ArticleAssetLink`.

**Step 5: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_ai_analysis.py::test_ai_analysis_creates_article_asset_links -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/signals/ai.py tests/signals/test_ai_analysis.py
git commit -m "feat: persist article asset links from AI analysis"
```

---

### Task 7: Add Event Candidate Frontend Page

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/router.js`
- Modify: `frontend/src/App.vue`
- Create: `frontend/src/views/EventCandidates.vue`
- Create: `frontend/src/__tests__/event-candidates-ui.test.js`

**Step 1: Write failing UI test**

Create test that mocks:

- `api.eventCandidates`
- `api.confirmEventCandidate`
- `api.dismissEventCandidate`

Assert:

- page renders candidate cards
- confirm button calls API
- dismiss button calls API
- candidate evidence URLs are visible

**Step 2: Run test**

```bash
cd frontend && npm test -- event-candidates-ui.test.js
```

Expected: FAIL.

**Step 3: Add API methods**

In `frontend/src/api.js`:

- `eventCandidates(params)`
- `confirmEventCandidate(id)`
- `dismissEventCandidate(id)`

**Step 4: Add route**

Add:

```js
{ path: '/event-candidates', name: 'event-candidates', component: () => import('./views/EventCandidates.vue') }
```

**Step 5: Implement view**

Display:

- title
- score
- category/event type
- confidence
- evidence article IDs/URLs
- confirm/dismiss buttons

Use compact workflow UI, not a marketing page.

**Step 6: Run test**

```bash
cd frontend && npm test -- event-candidates-ui.test.js
```

Expected: PASS.

**Step 7: Commit**

```bash
git add frontend/src/api.js frontend/src/router.js frontend/src/App.vue frontend/src/views/EventCandidates.vue frontend/src/__tests__/event-candidates-ui.test.js
git commit -m "feat: add event candidate review UI"
```

---

### Task 8: Add Asset Lens API

**Files:**
- Modify: `src/step2quant/web/repository.py`
- Modify: `src/step2quant/web/api.py`
- Modify: `src/step2quant/web/schemas.py`
- Test: `tests/web/test_asset_lens_api.py`

**Step 1: Write failing API test**

Seed:

- one `ArticleAssetLink` for `BTC`
- one signal cluster containing that article
- one `MarketEvent` linked to BTC

Assert:

```python
r = client.get("/api/assets/BTC")
assert r.status_code == 200
assert r.json()["symbol"] == "BTC"
assert len(r.json()["signals"]) == 1
assert len(r.json()["events"]) == 1
```

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/web/test_asset_lens_api.py -q
```

Expected: FAIL.

**Step 3: Implement schema**

Add:

- `AssetLensOut`
- `AssetSignalOut`
- `AssetEventOut`

**Step 4: Implement repository and route**

Route:

```text
GET /api/assets/{symbol}
```

Query params:

- `market`
- `limit`

**Step 5: Run test**

```bash
.venv/bin/python -m pytest tests/web/test_asset_lens_api.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/web/repository.py src/step2quant/web/api.py src/step2quant/web/schemas.py tests/web/test_asset_lens_api.py
git commit -m "feat: add asset lens API"
```

---

### Task 9: Add Asset Lens Frontend Page

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/router.js`
- Create: `frontend/src/views/AssetLens.vue`
- Create: `frontend/src/__tests__/asset-lens-ui.test.js`

**Step 1: Write failing test**

Assert `/assets/BTC` renders:

- latest signals
- confirmed events
- asset symbol header

**Step 2: Run test**

```bash
cd frontend && npm test -- asset-lens-ui.test.js
```

Expected: FAIL.

**Step 3: Add API method**

```js
assetLens: (symbol, params = {}) => request(`/assets/${symbol}?${new URLSearchParams(params)}`)
```

**Step 4: Implement `AssetLens.vue`**

Layout:

- compact asset header
- signal cluster list
- event timeline list
- no nested cards

**Step 5: Run test**

```bash
cd frontend && npm test -- asset-lens-ui.test.js
```

Expected: PASS.

**Step 6: Commit**

```bash
git add frontend/src/api.js frontend/src/router.js frontend/src/views/AssetLens.vue frontend/src/__tests__/asset-lens-ui.test.js
git commit -m "feat: add asset lens page"
```

---

### Task 10: Add Live Pipeline Status Table

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/009_pipeline_runs.py`
- Modify: `src/step2quant/signals/cli.py`
- Test: `tests/signals/test_cli.py`

**Step 1: Write failing test**

Test `run-pipeline` writes a `PipelineRun` row with:

- status
- scored_count
- analyzed_count
- cluster_count
- started_at
- finished_at

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_cli.py::test_run_pipeline_records_pipeline_run -q
```

Expected: FAIL.

**Step 3: Add model and migration**

Model fields:

- `id`
- `run_type`
- `status`
- `scored_count`
- `analyzed_count`
- `cluster_count`
- `error`
- `started_at`
- `finished_at`

**Step 4: Update CLI**

Wrap `run-pipeline` with status recording.

**Step 5: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_cli.py::test_run_pipeline_records_pipeline_run -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/009_pipeline_runs.py src/step2quant/signals/cli.py tests/signals/test_cli.py
git commit -m "feat: record signal pipeline runs"
```

---

### Task 11: Add Live Doctor Command

**Files:**
- Modify: `src/step2quant/signals/cli.py`
- Test: `tests/signals/test_cli.py`

**Step 1: Write failing test**

Add `step2quant-signals doctor --live`.

Mock:

- database engine/session
- source count
- pending article count
- latest pipeline run

Assert output includes:

- DB status
- AI config status
- source count
- pending article count
- latest pipeline run status

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_cli.py::test_doctor_live_reports_runtime_status -q
```

Expected: FAIL.

**Step 3: Implement live doctor**

Keep non-live `doctor` config-only.

`doctor --live` should call DB queries and fail clearly if DB is unreachable.

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/signals/test_cli.py::test_doctor_live_reports_runtime_status -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/cli.py tests/signals/test_cli.py
git commit -m "feat: add live signal pipeline doctor"
```

---

### Task 12: Optional GDELT Connector

**Files:**
- Create: `src/step2quant/ingest/gdelt_connector.py`
- Modify: `config/sources.yaml`
- Test: `tests/ingest/test_gdelt_connector.py`

**Step 1: Write failing test**

Use `httpx.MockTransport` or a fake fetcher to return a minimal GDELT API response.

Assert emitted `RawItem` includes:

- title
- URL
- source domain
- published timestamp

**Step 2: Run test**

```bash
.venv/bin/python -m pytest tests/ingest/test_gdelt_connector.py -q
```

Expected: FAIL.

**Step 3: Implement connector**

Do not enable GDELT by default until live query quality is reviewed.

Recommended initial query:

```text
(finance OR markets OR stocks OR inflation OR Fed OR SEC OR crypto OR Bitcoin)
```

**Step 4: Run test**

```bash
.venv/bin/python -m pytest tests/ingest/test_gdelt_connector.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/ingest/gdelt_connector.py tests/ingest/test_gdelt_connector.py config/sources.yaml
git commit -m "feat: add optional GDELT ingest connector"
```

---

## Implementation Order

Recommended order:

1. Tasks 1-2: Connector skeleton and RSS ingest adapter.
2. Tasks 3-4: Category taxonomy and rule preclassification.
3. Tasks 5-6: Article asset links and AI extraction.
4. Tasks 7-9: Event candidate and asset lens display.
5. Tasks 10-11: Pipeline run status and live doctor.
6. Task 12: GDELT connector after the core workflow is stable.

## Verification Gate

Before considering the merge complete, run:

```bash
.venv/bin/python -m pytest tests/test_config.py tests/test_models.py tests/test_source_loader.py tests/ingest tests/classification tests/signals tests/web tests/knowledge tests/skills -q
.venv/bin/python -m ruff check src tests
cd frontend && npm test
cd frontend && npm run build
```

Expected:

- all backend tests pass
- all frontend tests pass
- Vite build succeeds
- no ruff errors


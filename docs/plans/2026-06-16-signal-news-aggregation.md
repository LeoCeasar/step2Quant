# Signal News Aggregation Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a professional signal inbox for `step2Quant` that expands information sources, runs AI translation/summary/scoring, clusters similar news, displays only the highest-scoring representative article per cluster, and keeps the remaining similar articles as related links.

**Architecture:** Keep raw ingestion, AI analysis, and news aggregation as separate layers. `articles` remains the raw feed record; `article_analyses` stores structured AI outputs; `news_clusters` and `news_cluster_articles` store deduplicated/aggregated story groups; UI reads clusters, not raw articles, by default.

**Tech Stack:** Python 3, SQLAlchemy, Alembic migrations, FastAPI, Pydantic, PostgreSQL JSONB, Vue 3 + Vite, Vitest, pytest.

---

## Product Rules

- A "news cluster" is a group of articles describing the same story within a bounded time window.
- Only one representative article is shown in the main signal list.
- The representative article is the highest `final_signal_score`; ties use higher `source_reliability_score`, then newer `published_at`.
- Non-representative articles are shown as `related_articles` links inside the cluster card/detail.
- AI can create `event_candidates`, but cannot directly confirm `market_events`.
- Official/primary sources increase reliability but do not bypass deduplication.
- Social/hotlist sources can help discovery, but should not become representative when a stronger source is available.

## Target Data Flow

```text
source fetch
  -> raw Article
  -> canonical URL + content fingerprint
  -> heuristic pre-score
  -> AI analysis for qualified articles
  -> news cluster assignment
  -> representative article selection
  -> signal inbox UI
  -> optional event candidate
  -> optional confirmed market event
```

## Scoring Contract

```text
final_signal_score =
  0.25 * source_reliability_score +
  0.20 * market_sensitivity_score +
  0.15 * novelty_score +
  0.15 * persistence_score +
  0.10 * cross_source_confirmation_score +
  0.10 * asset_relevance_score +
  0.05 * timeliness_score
```

`regime_candidate` is true when:

```text
final_signal_score >= 8.0
and persistence_score >= 7.0
and (official_source is true or cross_source_count >= 2)
```

---

### Task 1: Add Analysis And Cluster Models

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/005_signal_news_aggregation.py`
- Test: `tests/test_models.py`

**Step 1: Write the failing model test**

Add a test that creates:
- one `Source`
- three `Article` rows
- three `ArticleAnalysis` rows
- one `NewsCluster`
- three `NewsClusterArticle` rows

Assert:
- the cluster has exactly one representative article
- related articles can be queried separately
- deleting a cluster deletes cluster membership rows

**Step 2: Run test to verify it fails**

Run:

```bash
pytest tests/test_models.py -q
```

Expected: FAIL because `ArticleAnalysis`, `NewsCluster`, and `NewsClusterArticle` do not exist.

**Step 3: Implement SQLAlchemy models**

Add these models:

```python
class ArticleAnalysis(Base):
    __tablename__ = "article_analyses"
    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    article_id = mapped_column(UUID(as_uuid=True), ForeignKey("articles.id"), unique=True, nullable=False)
    language = mapped_column(String(16), default="unknown", nullable=False)
    title_zh = mapped_column(Text, nullable=True)
    summary_zh = mapped_column(Text, nullable=True)
    category = mapped_column(String(64), default="other", nullable=False)
    entities = mapped_column(JSONB, default=list, nullable=False)
    tickers = mapped_column(JSONB, default=list, nullable=False)
    asset_classes = mapped_column(JSONB, default=list, nullable=False)
    source_reliability_score = mapped_column(Integer, default=0, nullable=False)
    market_sensitivity_score = mapped_column(Integer, default=0, nullable=False)
    novelty_score = mapped_column(Integer, default=0, nullable=False)
    persistence_score = mapped_column(Integer, default=0, nullable=False)
    cross_source_confirmation_score = mapped_column(Integer, default=0, nullable=False)
    asset_relevance_score = mapped_column(Integer, default=0, nullable=False)
    timeliness_score = mapped_column(Integer, default=0, nullable=False)
    final_signal_score = mapped_column(Integer, default=0, nullable=False)
    confidence = mapped_column(String(32), default="medium", nullable=False)
    reasoning_zh = mapped_column(Text, nullable=True)
    score_breakdown = mapped_column(JSONB, default=dict, nullable=False)
    regime_candidate = mapped_column(Boolean, default=False, nullable=False)
    ai_model = mapped_column(String(128), nullable=True)
    prompt_version = mapped_column(String(64), nullable=True)
    analyzed_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

Add `NewsCluster`:

```python
class NewsCluster(Base):
    __tablename__ = "news_clusters"
    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_key = mapped_column(String(128), unique=True, nullable=False)
    title = mapped_column(Text, nullable=False)
    summary_zh = mapped_column(Text, nullable=True)
    category = mapped_column(String(64), default="other", nullable=False)
    asset_classes = mapped_column(JSONB, default=list, nullable=False)
    tickers = mapped_column(JSONB, default=list, nullable=False)
    representative_article_id = mapped_column(UUID(as_uuid=True), ForeignKey("articles.id"), nullable=True)
    final_signal_score = mapped_column(Integer, default=0, nullable=False)
    article_count = mapped_column(Integer, default=0, nullable=False)
    source_count = mapped_column(Integer, default=0, nullable=False)
    first_seen_at = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at = mapped_column(DateTime(timezone=True), nullable=False)
    status = mapped_column(String(32), default="active", nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
```

Add `NewsClusterArticle`:

```python
class NewsClusterArticle(Base):
    __tablename__ = "news_cluster_articles"
    cluster_id = mapped_column(UUID(as_uuid=True), ForeignKey("news_clusters.id"), primary_key=True)
    article_id = mapped_column(UUID(as_uuid=True), ForeignKey("articles.id"), primary_key=True)
    similarity_score = mapped_column(Integer, default=0, nullable=False)
    is_representative = mapped_column(Boolean, default=False, nullable=False)
    added_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

**Step 4: Add migration**

Create `005_signal_news_aggregation.py` with:
- `article_analyses`
- `news_clusters`
- `news_cluster_articles`
- indexes on `article_analyses.final_signal_score`, `article_analyses.regime_candidate`, `news_clusters.final_signal_score`, `news_clusters.last_seen_at`, `news_clusters.status`

**Step 5: Run tests**

Run:

```bash
pytest tests/test_models.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/005_signal_news_aggregation.py tests/test_models.py
git commit -m "feat: add signal analysis and news cluster models"
```

---

### Task 2: Add Canonicalization And Similarity Utilities

**Files:**
- Create: `src/step2quant/signals/__init__.py`
- Create: `src/step2quant/signals/canonical.py`
- Create: `src/step2quant/signals/similarity.py`
- Test: `tests/signals/test_canonical.py`
- Test: `tests/signals/test_similarity.py`

**Step 1: Write failing tests**

Test cases:
- UTM parameters are removed from URLs.
- trailing slashes are normalized.
- titles with punctuation differences still match.
- different tickers should reduce similarity.
- same title within a 48-hour window should create the same cluster candidate.

**Step 2: Run tests**

```bash
pytest tests/signals/test_canonical.py tests/signals/test_similarity.py -q
```

Expected: FAIL because modules do not exist.

**Step 3: Implement utilities**

Implement:
- `canonical_url(url: str) -> str`
- `normalize_title(title: str) -> str`
- `fingerprint_text(text: str) -> str`
- `token_similarity(a: str, b: str) -> int`
- `cluster_candidate_key(title: str, published_at: datetime | None, category: str, tickers: list[str]) -> str`

Use only standard library for v1. Avoid embeddings in the first implementation.

**Step 4: Run tests**

```bash
pytest tests/signals/test_canonical.py tests/signals/test_similarity.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals tests/signals
git commit -m "feat: add signal canonicalization utilities"
```

---

### Task 3: Add Article Analysis Repository And Schemas

**Files:**
- Modify: `src/step2quant/web/repository.py`
- Modify: `src/step2quant/web/schemas.py`
- Test: `tests/web/test_signals_api.py`

**Step 1: Write failing API repository tests**

Create fixture data:
- 1 high-score cluster with 3 articles
- 1 low-score cluster with 2 articles

Assert:
- `list_signal_clusters(min_score=7)` returns only the high-score cluster
- response includes representative article
- response includes related articles but excludes the representative from related list
- result ordering is `final_signal_score desc`, then `last_seen_at desc`

**Step 2: Run test**

```bash
pytest tests/web/test_signals_api.py -q
```

Expected: FAIL because repository functions and schemas do not exist.

**Step 3: Add response schemas**

Add:
- `ArticleAnalysisOut`
- `SignalArticleOut`
- `RelatedArticleOut`
- `SignalClusterOut`

`SignalClusterOut` must include:
- `id`
- `title`
- `summary_zh`
- `category`
- `asset_classes`
- `tickers`
- `final_signal_score`
- `article_count`
- `source_count`
- `first_seen_at`
- `last_seen_at`
- `representative_article`
- `related_articles`
- `regime_candidate`

**Step 4: Add repository functions**

Add:
- `list_signal_clusters(...)`
- `get_signal_cluster(cluster_id)`
- `list_cluster_related_articles(cluster_id, representative_article_id)`

Use SQLAlchemy eager loading or explicit joins to avoid N+1 queries.

**Step 5: Run test**

```bash
pytest tests/web/test_signals_api.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/web/repository.py src/step2quant/web/schemas.py tests/web/test_signals_api.py
git commit -m "feat: expose signal cluster repository schemas"
```

---

### Task 4: Add Signal API Routes

**Files:**
- Modify: `src/step2quant/web/api.py`
- Test: `tests/web/test_signals_api.py`

**Step 1: Write failing route tests**

Test:
- `GET /api/signals` returns cluster cards.
- `GET /api/signals?min_score=8&category=crypto_regulation` filters correctly.
- `GET /api/signals/{cluster_id}` returns related articles.
- unknown cluster returns `404`.

**Step 2: Run test**

```bash
pytest tests/web/test_signals_api.py -q
```

Expected: FAIL with 404.

**Step 3: Implement router**

Add:

```python
signals = APIRouter(prefix="/api/signals", tags=["signals"])
```

Routes:
- `GET /api/signals`
- `GET /api/signals/{cluster_id}`

Query params:
- `min_score: int | None = Query(default=None, ge=0, le=10)`
- `category: str | None`
- `asset_class: str | None`
- `ticker: str | None`
- `regime_candidate: bool | None`
- `limit: int = Query(default=50, le=200)`
- `offset: int = 0`

Register with `app.include_router(signals)`.

**Step 4: Run test**

```bash
pytest tests/web/test_signals_api.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/web/api.py tests/web/test_signals_api.py
git commit -m "feat: add signal cluster API"
```

---

### Task 5: Add Aggregation Service

**Files:**
- Create: `src/step2quant/signals/aggregation.py`
- Test: `tests/signals/test_aggregation.py`

**Step 1: Write failing aggregation tests**

Test:
- three similar articles become one cluster.
- highest score article becomes representative.
- related articles exclude representative.
- adding a better article later updates `representative_article_id`.
- source count counts distinct sources.
- cluster title follows representative article's Chinese title when available.

**Step 2: Run test**

```bash
pytest tests/signals/test_aggregation.py -q
```

Expected: FAIL because service does not exist.

**Step 3: Implement service**

Add:
- `assign_article_to_cluster(s: Session, article_id: UUID) -> NewsCluster`
- `refresh_cluster_representative(s: Session, cluster_id: UUID) -> None`
- `rebuild_clusters(s: Session, since: datetime | None = None) -> int`

Representative selection:

```text
ORDER BY
  article_analyses.final_signal_score DESC,
  article_analyses.source_reliability_score DESC,
  articles.published_at DESC NULLS LAST,
  articles.fetched_at DESC
```

Cluster matching v1:
- same category
- overlapping ticker or asset class
- title similarity >= 70
- published dates within 48 hours

If no match, create a new cluster.

**Step 4: Run test**

```bash
pytest tests/signals/test_aggregation.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/aggregation.py tests/signals/test_aggregation.py
git commit -m "feat: aggregate similar articles into signal clusters"
```

---

### Task 6: Add Heuristic Pre-Scoring

**Files:**
- Create: `src/step2quant/signals/scoring.py`
- Test: `tests/signals/test_scoring.py`

**Step 1: Write failing scoring tests**

Test:
- official source receives higher source reliability.
- regulation/approval/ban/lawsuit/ETF/rate/sanction keywords increase market sensitivity.
- recent articles score higher than stale articles.
- multi-source confirmation increases confirmation score.
- final score stays between 0 and 10.

**Step 2: Run test**

```bash
pytest tests/signals/test_scoring.py -q
```

Expected: FAIL because scoring module does not exist.

**Step 3: Implement scoring**

Add:
- `ScoreBreakdown` dataclass
- `score_article_heuristic(article, source, related_count=0) -> ScoreBreakdown`
- `final_signal_score(breakdown: ScoreBreakdown) -> int`

Keep this deterministic and testable. AI can later override or refine fields, but this gives a cheap first-pass filter.

**Step 4: Run test**

```bash
pytest tests/signals/test_scoring.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/scoring.py tests/signals/test_scoring.py
git commit -m "feat: add heuristic signal scoring"
```

---

### Task 7: Add AI Analysis Job Interface

**Files:**
- Create: `src/step2quant/signals/ai.py`
- Create: `src/step2quant/signals/prompts.py`
- Create: `tests/signals/test_ai_analysis.py`
- Modify: `config/settings.yaml`
- Modify: `config/secrets.env.example`

**Step 1: Write failing tests with a fake client**

Test:
- AI response JSON is parsed into `ArticleAnalysis`.
- invalid JSON raises a controlled error.
- low heuristic score articles are skipped.
- prompt version and model name are stored.

**Step 2: Run test**

```bash
pytest tests/signals/test_ai_analysis.py -q
```

Expected: FAIL because AI module does not exist.

**Step 3: Implement AI interface**

Add a client boundary:

```python
class AIClient(Protocol):
    def analyze_article(self, payload: dict) -> dict: ...
```

Add:
- `build_article_analysis_prompt(article, source, heuristic_score)`
- `parse_article_analysis_response(data)`
- `analyze_pending_articles(s, client, min_heuristic_score=5, limit=50)`

The AI output must be structured JSON with:
- `title_zh`
- `summary_zh`
- `category`
- `entities`
- `tickers`
- `asset_classes`
- `score_breakdown`
- `final_signal_score`
- `confidence`
- `reasoning_zh`
- `regime_candidate`

**Step 4: Config**

Add settings:
- `ai.enabled`
- `ai.model`
- `ai.base_url`
- `ai.min_heuristic_score`
- `ai.batch_mode`
- `ai.max_articles_per_run`

**Step 5: Run test**

```bash
pytest tests/signals/test_ai_analysis.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/signals/ai.py src/step2quant/signals/prompts.py tests/signals/test_ai_analysis.py config/settings.yaml config/secrets.env.example
git commit -m "feat: add structured AI article analysis job"
```

---

### Task 8: Add Signal CLI

**Files:**
- Create: `src/step2quant/signals/cli.py`
- Modify: `pyproject.toml`
- Test: `tests/signals/test_cli.py`

**Step 1: Write failing CLI tests**

Test commands:
- `step2quant-signals score-pending`
- `step2quant-signals analyze-pending`
- `step2quant-signals rebuild-clusters`

**Step 2: Run test**

```bash
pytest tests/signals/test_cli.py -q
```

Expected: FAIL.

**Step 3: Implement CLI**

Use Click, matching existing project CLI style.

Commands:
- `score-pending --limit 100`
- `analyze-pending --limit 50`
- `rebuild-clusters --since 2026-06-01`

Each command prints a short count summary.

**Step 4: Run test**

```bash
pytest tests/signals/test_cli.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/signals/cli.py pyproject.toml tests/signals/test_cli.py
git commit -m "feat: add signal processing CLI"
```

---

### Task 9: Add Source Metadata And Curated Source Expansion

**Files:**
- Modify: `src/step2quant/core/models.py`
- Modify: `migrations/versions/005_signal_news_aggregation.py` or create `006_source_metadata.py`
- Modify: `config/sources.yaml`
- Test: `tests/test_source_loader.py`
- Test: `tests/web/test_feed_api.py`

**Step 1: Write failing source metadata tests**

Assert source loader accepts:
- `source_type`
- `region`
- `asset_scope`
- `reliability_weight`
- `legal_mode`
- `priority`
- `poll_interval_minutes`

**Step 2: Run tests**

```bash
pytest tests/test_source_loader.py tests/web/test_feed_api.py -q
```

Expected: FAIL because metadata is not loaded or exposed.

**Step 3: Implement metadata fields**

Add fields to `Source`:
- `source_type`
- `region`
- `asset_scope`
- `reliability_weight`
- `legal_mode`
- `priority`
- `poll_interval_minutes`

Expose these in `SourceOut`.

**Step 4: Expand sources conservatively**

Add curated groups:
- official macro/regulatory
- US market news
- crypto regulation
- China/HK market/regulatory
- AI/semiconductor industry

Disable noisy/social discovery sources by default unless they have high precision.

**Step 5: Run tests**

```bash
pytest tests/test_source_loader.py tests/web/test_feed_api.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions config/sources.yaml tests/test_source_loader.py tests/web/test_feed_api.py
git commit -m "feat: add source metadata and curated signal sources"
```

---

### Task 10: Build Signal Inbox Frontend

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/router.js`
- Modify: `frontend/src/App.vue`
- Create: `frontend/src/views/SignalInbox.vue`
- Create: `frontend/src/__tests__/signals-ui.test.js`

**Step 1: Write failing UI tests**

Test:
- `/signals` route renders signal cluster cards.
- only representative article title is visible in the main card.
- related articles are visible inside a collapsed/expanded area.
- filter controls call API with `min_score`, `category`, `asset_class`, `ticker`, `regime_candidate`.

**Step 2: Run frontend tests**

```bash
cd frontend && npm test -- signals-ui.test.js
```

Expected: FAIL.

**Step 3: Add API methods**

Add:
- `signalClusters(params)`
- `signalCluster(id)`

**Step 4: Add route and nav**

Add route:

```js
{ path: '/signals', name: 'signals', component: () => import('./views/SignalInbox.vue') }
```

Add top nav:

```html
<RouterLink to="/signals">信号聚合</RouterLink>
```

**Step 5: Implement SignalInbox**

UI requirements:
- dense professional card layout
- score badge
- category / asset / ticker filters
- representative article title, source, time, Chinese summary
- reason text: `reasoning_zh`
- related article links collapsed by default
- clear empty state
- loading and error states

Do not open a new page for details in v1; expand cluster inline.

**Step 6: Run frontend tests**

```bash
cd frontend && npm test -- signals-ui.test.js
```

Expected: PASS.

**Step 7: Commit**

```bash
git add frontend/src/api.js frontend/src/router.js frontend/src/App.vue frontend/src/views/SignalInbox.vue frontend/src/__tests__/signals-ui.test.js
git commit -m "feat: add signal aggregation inbox UI"
```

---

### Task 11: Connect Signal Clusters To Event Candidates

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/006_event_candidates.py`
- Modify: `src/step2quant/web/repository.py`
- Modify: `src/step2quant/web/api.py`
- Modify: `src/step2quant/web/schemas.py`
- Test: `tests/web/test_event_candidates_api.py`

**Step 1: Write failing tests**

Test:
- high-score regime candidate cluster can create an event candidate.
- event candidate keeps evidence article links.
- event candidate can be confirmed into `market_events`.
- confirming does not delete the source signal cluster.

**Step 2: Run test**

```bash
pytest tests/web/test_event_candidates_api.py -q
```

Expected: FAIL.

**Step 3: Add EventCandidate model**

Fields:
- `id`
- `cluster_id`
- `title`
- `summary`
- `event_type`
- `region`
- `asset_classes`
- `impact_direction`
- `regime_score`
- `confidence`
- `evidence_article_ids`
- `status`
- `created_at`
- `updated_at`

**Step 4: Add API**

Routes:
- `POST /api/signals/{cluster_id}/event-candidate`
- `GET /api/event-candidates`
- `POST /api/event-candidates/{id}/confirm`
- `POST /api/event-candidates/{id}/dismiss`

**Step 5: Run test**

```bash
pytest tests/web/test_event_candidates_api.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/006_event_candidates.py src/step2quant/web tests/web/test_event_candidates_api.py
git commit -m "feat: connect signal clusters to event candidates"
```

---

### Task 12: Final Verification

**Files:**
- No new files unless fixing issues found by verification.

**Step 1: Backend test suite**

Run:

```bash
pytest tests/test_models.py tests/test_source_loader.py tests/signals tests/web -q
```

Expected: PASS.

**Step 2: Frontend test suite**

Run:

```bash
cd frontend && npm test
```

Expected: PASS.

**Step 3: Build frontend**

Run:

```bash
cd frontend && npm run build
```

Expected: build succeeds and writes `frontend/dist`.

**Step 4: Manual smoke**

Run:

```bash
python -m step2quant.web
```

Open:
- `/signals`
- `/feed`
- `/events`

Verify:
- `/signals` shows cluster cards.
- Each card shows only the highest-scoring representative article.
- Related articles are accessible as links inside the card.
- Filters update results.
- Candidate event creation does not create confirmed market events without explicit confirmation.

**Step 5: Commit verification fixes**

```bash
git status --short
git add <changed files>
git commit -m "test: verify signal aggregation workflow"
```


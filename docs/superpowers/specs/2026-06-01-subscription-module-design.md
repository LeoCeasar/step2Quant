# step2Quant — Subscription Module Design

**Date**: 2026-06-01
**Author**: brainstormed with Claude
**Status**: Draft — pending review
**Module**: 1 of 5 (Information Collection + Push)

---

## 1. Context & Goals

### 1.1 Bigger picture

`step2Quant` is a personal pipeline turning **trading ideas → executable strategies**. The end-state has five stages:

```
[1] Information Collection  →  [2] AI Analysis & Filtering  →  [3] Strategy Extraction  →  [4] Backtest  →  [5] Report & Push
```

The seed sources are 18 finance/trading websites from Ernest Chan-style references (Table 2-1 "Sources of Trading Ideas"): SSRN, NBER, HBS, NYTimes (Mark Hulbert), Economist (Buttonwood), Yahoo Finance, SeekingAlpha, TheStreet, TheKirkReport, AleaBlog, AbnormalReturns, brettsteenbarger, epcha.blogspot.com, Elitetrader, wealth-lab, sfomag, etc.

### 1.2 Scope of this module

**In scope (now):**
- Daily collection of new article metadata from the source list
- Deduplication and persistence
- Daily digest email push

**Out of scope (later modules, but interfaces reserved):**
- Full-text extraction
- LLM summarization / topic tagging
- Strategy DSL extraction
- Backtesting
- Report PDF generation

### 1.3 Non-functional requirements

| Requirement | Decision |
|---|---|
| Granularity | Micro-collection: title + URL + published_at only |
| Push channel | Email (SMTP) |
| Runtime | Local Mac, scheduled by launchd |
| Language | Python 3.12+ |
| State store | Postgres (local, single instance) |
| Source extensibility | YAML config + unified `SourceAdapter` interface |
| Anti-blocking | Medium: UA rotation + jitter + ETag + retries, Playwright fallback |
| Extensibility | Downstream modules must integrate without modifying this module |

---

## 2. Architecture (Approach B — Event-driven, three stages)

```
                    ┌───────────────────────────────┐
                    │   articles (Postgres table)    │
                    │   ─ central event ledger       │
                    └───────────────────────────────┘
                       ▲                          ▲
                       │ INSERT                   │ UPDATE digest_sent_at
                       │                          │
   06:00 cron ─►  collector.py            06:15 cron ─►  notifier.py
                  │                                       │
                  ├─ load sources.yaml                    ├─ SELECT WHERE digest_sent_at IS NULL
                  ├─ fan-out via SourceAdapter            ├─ group by source
                  ├─ FetchClient (UA/ETag/jitter)         ├─ Jinja2 render (html + text)
                  ├─ Playwright fallback if needed        ├─ SMTP send (retry x3)
                  └─ INSERT (dedup via UNIQUE)            └─ UPDATE on success
```

**Why this beats a monolithic pipeline (Approach A):**
- One source's failure does not block other sources or the digest
- Postgres acts as the message bus for downstream modules (no extra MQ infra)
- SMTP failure does not lose data — re-run notifier next day, articles join next digest

---

## 3. Directory Layout

```
step2Quant/
├── pyproject.toml
├── config/
│   ├── sources.yaml
│   ├── settings.yaml
│   └── secrets.env                      # gitignored
├── src/step2quant/
│   ├── core/
│   │   ├── models.py                    # SQLAlchemy ORM
│   │   ├── db.py                        # Engine / Session factory
│   │   ├── config.py                    # Pydantic Settings
│   │   └── logging.py                   # structlog config
│   ├── adapters/                        # extension point
│   │   ├── base.py                      # SourceAdapter Protocol + RawArticle DTO
│   │   ├── rss.py
│   │   ├── html_list.py
│   │   ├── ssrn.py
│   │   ├── playwright_html.py
│   │   └── __init__.py                  # REGISTRY dict
│   ├── fetching/
│   │   ├── client.py                    # httpx + UA + ETag + retries
│   │   └── browser.py                   # Playwright singleton + stealth
│   ├── pipeline/
│   │   ├── collector.py                 # entry: ingest
│   │   └── notifier.py                  # entry: send digest
│   ├── notification/
│   │   ├── renderer.py                  # Jinja2 → (html, text)
│   │   ├── email.py                     # SMTP sender
│   │   └── templates/
│   │       ├── digest.html.j2
│   │       └── digest.txt.j2
│   └── future/
│       ├── interfaces.py                # Protocols for downstream modules
│       └── README.md
├── migrations/                          # Alembic
├── tests/
│   ├── fixtures/                        # captured RSS/HTML samples
│   ├── cassettes/                       # pytest-recording cassettes
│   ├── adapters/
│   ├── fetching/
│   ├── pipeline/
│   ├── notification/
│   └── health/
└── scripts/launchd/
    ├── com.step2quant.collector.plist
    ├── com.step2quant.notifier.plist
    └── install.sh
```

---

## 4. Data Model

### 4.1 Tables (Alembic initial migration)

```python
class Article(Base):
    __tablename__ = "articles"
    id              = Column(UUID, primary_key=True, default=uuid4)
    source_id       = Column(UUID, ForeignKey("sources.id"), nullable=False)
    external_id     = Column(String, nullable=False)      # RSS GUID / URL hash
    url             = Column(Text, nullable=False)
    title           = Column(Text, nullable=False)
    published_at    = Column(DateTime(timezone=True), nullable=True)
    fetched_at      = Column(DateTime(timezone=True), nullable=False, default=now)
    raw_meta        = Column(JSONB, nullable=False, default=dict)

    # Pipeline state columns — one per downstream module
    digest_sent_at      = Column(DateTime(timezone=True), nullable=True)   # this module
    ai_processed_at     = Column(DateTime(timezone=True), nullable=True)   # Module 2
    strategy_id         = Column(UUID, ForeignKey("strategies.id"), nullable=True)  # Module 3
    backtest_id         = Column(UUID, ForeignKey("backtests.id"), nullable=True)   # Module 4
    report_id           = Column(UUID, ForeignKey("reports.id"), nullable=True)     # Module 5

    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_article_source_external"),
        Index("ix_articles_digest_pending", "digest_sent_at",
              postgresql_where=Column("digest_sent_at").is_(None)),
    )

class Source(Base):
    __tablename__ = "sources"
    id                    = Column(UUID, primary_key=True, default=uuid4)
    slug                  = Column(String, unique=True, nullable=False)
    name                  = Column(String, nullable=False)
    adapter               = Column(String, nullable=False)   # rss / html_list / ssrn / playwright_html
    enabled               = Column(Boolean, nullable=False, default=True)
    prefers_browser       = Column(Boolean, nullable=False, default=False)
    last_run_at           = Column(DateTime(timezone=True), nullable=True)
    last_success_at       = Column(DateTime(timezone=True), nullable=True)
    consecutive_failures  = Column(Integer, nullable=False, default=0)
    last_error            = Column(Text, nullable=True)
    etag                  = Column(String, nullable=True)
    last_modified         = Column(String, nullable=True)

class DigestRun(Base):
    __tablename__ = "digest_runs"
    id            = Column(UUID, primary_key=True, default=uuid4)
    run_at        = Column(DateTime(timezone=True), nullable=False, default=now)
    article_count = Column(Integer, nullable=False)
    status        = Column(Enum("success", "failed", "empty", name="digest_status"))
    error         = Column(Text, nullable=True)

# Skeleton tables for downstream modules (built now so FKs are valid)
class Strategy(Base):
    __tablename__ = "strategies"
    id         = Column(UUID, primary_key=True, default=uuid4)
    name       = Column(String, nullable=True)
    spec       = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=now)

class Backtest(Base):
    __tablename__ = "backtests"
    id          = Column(UUID, primary_key=True, default=uuid4)
    strategy_id = Column(UUID, ForeignKey("strategies.id"), nullable=True)
    metrics     = Column(JSONB, nullable=False, default=dict)
    ran_at      = Column(DateTime(timezone=True), nullable=False, default=now)

class Report(Base):
    __tablename__ = "reports"
    id          = Column(UUID, primary_key=True, default=uuid4)
    backtest_id = Column(UUID, ForeignKey("backtests.id"), nullable=True)
    pdf_path    = Column(String, nullable=True)
    created_at  = Column(DateTime(timezone=True), nullable=False, default=now)
```

### 4.2 Design rationale

- `articles` is the **central event ledger**. Each downstream module owns one nullable column (`*_at` timestamp or `*_id` FK). Queries are always `WHERE xxx_at IS NULL`.
- The partial index on `digest_sent_at IS NULL` keeps notifier scans cheap even at millions of rows.
- `(source_id, external_id)` UNIQUE constraint is the dedup mechanism — no separate dedup table.
- `raw_meta JSONB` preserves all source-emitted fields without schema migration; future modules consume directly.
- Downstream tables (`strategies`, `backtests`, `reports`) are created as **empty skeletons** in the initial migration so FKs are valid; later modules add columns via their own migrations.

---

## 5. Source Adapter Interface

### 5.1 Contract

```python
# src/step2quant/adapters/base.py
from typing import Protocol, Iterable
from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class RawArticle:
    external_id: str
    url: str
    title: str
    published_at: datetime | None
    raw_meta: dict

@dataclass
class SourceState:
    """Passed to fetch() so adapters can use conditional requests"""
    etag: str | None
    last_modified: str | None
    last_run_at: datetime | None

class SourceAdapter(Protocol):
    name: str                          # 'rss' / 'html_list' / 'ssrn' / 'playwright_html'

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        """
        Returns latest items (may include already-seen ones — dedup is collector's job).
        Idempotent: two consecutive calls produce comparable results.
        Raises on transport / parse errors — collector catches and bumps failure counter.
        """

# Fetcher routing is determined by adapter type alone:
#   - 'playwright_html' adapters always use BrowserFetcher
#   - all others use FetchClient (httpx); on Cloudflare-like responses,
#     FetchClient raises NeedsBrowser and the collector temporarily upgrades
#     the source to BrowserFetcher (sets sources.prefers_browser = true).
```

### 5.2 Built-in adapters

| Adapter | Sources |
|---|---|
| `rss` | yahoo finance, SeekingAlpha public feed, Brett Steenbarger blog, epcha.blogspot, AbnormalReturns, TheStreet, AleaBlog |
| `html_list` | TheKirkReport, TradingMarkets, Elitetrader forum index, wealth-lab |
| `ssrn` | SSRN, NBER (uses official JSON APIs) |
| `playwright_html` | Fallback for JS-rendered / Cloudflare-protected sources |

NYTimes Mark Hulbert and Economist Buttonwood columns each have a public RSS feed; they use `adapter: rss` with the column-specific feed URL — no dedicated adapter class.

### 5.3 YAML configuration

```yaml
# config/sources.yaml
- slug: seeking_alpha
  name: 寻找阿尔法
  adapter: rss
  url: https://seekingalpha.com/feed.xml
  enabled: true

- slug: ssrn_finance
  name: SSRN 金融板块
  adapter: ssrn
  params:
    network_id: 203
    max_per_run: 30
  enabled: true

- slug: kirk_report
  name: 科克报告
  adapter: html_list
  url: https://www.thekirkreport.com/
  params:
    item_selector: "article.post"
    title_selector: "h2.entry-title a"
    link_selector: "h2.entry-title a@href"
    date_selector: "time.published@datetime"
  enabled: true

- slug: elite_trader
  name: 精英交易员论坛
  adapter: playwright_html
  url: https://www.elitetrader.com/forums/
  params:
    item_selector: "li.discussionListItem"
    title_selector: "h3.title a"
    link_selector: "h3.title a@href"
    wait_for: "li.discussionListItem"
  enabled: false
```

### 5.4 Registration

```python
# src/step2quant/adapters/__init__.py
REGISTRY: dict[str, type[SourceAdapter]] = {
    "rss": RssAdapter,
    "html_list": HtmlListAdapter,
    "ssrn": SsrnAdapter,
    "playwright_html": PlaywrightHtmlAdapter,
}

def build(adapter_name: str, **params) -> SourceAdapter:
    return REGISTRY[adapter_name](**params)
```

**Adding a new source = one YAML entry (if reusing an adapter) or one new class + one REGISTRY line (if a new adapter type).**

---

## 6. Anti-Blocking Layer (`fetching/`)

### 6.1 Flow

```
adapter.fetch()
    └─► FetchClient.get(url, source_state)
            ├─ Sleep random(min_delay, max_delay)
            ├─ Pick UA from pool (5–8 real browser UAs)
            ├─ Inject ETag / If-Modified-Since from state
            ├─ httpx GET (http2=True)
            ├─ 304 → return NotModified
            ├─ 429 → raise RateLimited(Retry-After)
            ├─ 403/503 + Cloudflare signal → raise NeedsBrowser
            ├─ Other 5xx / transport error → tenacity retry (exp backoff)
            └─ 200 → return FetchResult(body, headers)
```

When `NeedsBrowser` bubbles up, the collector:
1. Retries this run with `BrowserFetcher` (Playwright)
2. Sets `sources.prefers_browser = true`
3. Future runs skip httpx and go straight to Playwright

### 6.2 Defaults

| Setting | Value |
|---|---|
| Per-source min delay | 3s |
| Per-source max delay | 15s |
| Global concurrency | 4 (different sources; same source serial) |
| Per-source max requests / run | 20 |
| Retry attempts | 3, exponential jitter 2–30s |
| Respect robots.txt | Yes (`urllib.robotparser`) |

### 6.3 Out of scope

- Proxy pool (overkill for home-IP micro-collection; defer until first ban)
- CAPTCHA solving (give up + log on captcha; manual review)
- Residential proxy services (paid; revisit if needed)

---

## 7. Email Push (`notification/`)

### 7.1 Flow

```
notifier.run_once()
    ├─ SELECT articles WHERE digest_sent_at IS NULL
    │   ORDER BY source_id, published_at DESC
    │   LIMIT settings.max_per_digest          (default 200)
    │
    ├─ group by source → DigestPayload
    ├─ renderer.render(payload) → (html, text)
    ├─ if empty and policy=skip → log + return
    ├─ EmailSender.send(html, text)            (tenacity retry x3)
    ├─ UPDATE articles SET digest_sent_at = now() WHERE id IN (...)
    └─ INSERT INTO digest_runs (...)
```

### 7.2 Templates

- **HTML** (`templates/digest.html.j2`): inline CSS, table-based layout (Gmail/Outlook compatible), grouped by source, failures listed in a yellow callout at bottom.
- **Text** (`templates/digest.txt.j2`): mirror structure in markdown; reused later for Telegram if added.

### 7.3 Subject line

```
step2Quant Daily — 2026-06-01 · 23 new
[ALERT] step2Quant Daily — 2026-06-01 · 23 new        (if any source has consecutive_failures >= 3)
```

### 7.4 Settings

```yaml
email:
  provider: smtp
  host: smtp.gmail.com
  port: 587
  username_env: SMTP_USER
  password_env: SMTP_PASS
  from_addr: step2quant-bot@gmail.com
  to_addr: rrong0816@gmail.com
  subject_template: "step2Quant Daily — {date} · {count} new"

digest:
  max_per_digest: 200
  empty_digest_policy: skip
  failure_digest_policy: include
  group_by: source            # future: 'topic' | 'strategy_signal' | 'backtest_passed'
```

### 7.5 Atomicity guarantee

`UPDATE digest_sent_at` is executed **only after** `send()` returns success. SMTP failure ⇒ articles remain pending ⇒ next run re-bundles them. No data loss. Duplicate emails are theoretically possible if the SMTP connection drops between server-side acceptance and client-side acknowledgment, but acceptable for a personal-tool blast radius (user receives the same digest twice in the worst case).

---

## 8. Scheduling (launchd) & Observability

### 8.1 launchd over cron

`launchd` chosen because: it catches up missed runs after Mac wake, can inject full environment variables, and writes stdout/stderr to specified paths without `MAILTO`.

### 8.2 Two plists

- `com.step2quant.collector.plist` — `Hour=6, Minute=0`
- `com.step2quant.notifier.plist` — `Hour=6, Minute=15`

The 15-minute gap gives collector time to finish. They are decoupled: collector failure does not prevent notifier from sending whatever is already in the DB; notifier failure does not lose collected articles.

Logs land in `~/Library/Logs/step2quant/{collector,notifier}.{out,err}.log`.

An `install.sh` script copies plists into `~/Library/LaunchAgents/` and `launchctl load`s them.

### 8.3 Three-layer observability

**Layer 1 — Structured logs (`structlog` JSON lines)**
```python
log.info("source.fetched", slug="ssrn_finance", new=5, elapsed_ms=1240)
log.warning("source.failed", slug="elite_trader", error="NeedsBrowser", consecutive_failures=2)
```
Query with `jq` on the log file.

**Layer 2 — Database tables**
`sources.consecutive_failures`, `sources.last_error`, `digest_runs` provide a permanent audit trail. Any time:
```sql
SELECT slug, consecutive_failures, last_error, last_success_at
FROM sources WHERE consecutive_failures > 0
ORDER BY consecutive_failures DESC;
```

**Layer 3 — Email-embedded alerts**
- Per-day digest already lists failed sources in a yellow callout.
- Subject line prefixed `[ALERT]` if any source has `consecutive_failures >= 3`.

No Prometheus, Sentry, or Slack — overkill for single-machine micro-collection.

### 8.4 Failure handling matrix

| Failure type | Collector behavior | Scope |
|---|---|---|
| Single source HTTP 4xx/5xx | Skip source, `consecutive_failures += 1`, continue | one source |
| Single source parse error | Same | one source |
| Postgres unreachable | Abort run, write to stderr log | full stop |
| Playwright launch fails (only when source requires browser) | Treat as single-source failure for this run; leave `prefers_browser` unchanged so next run still attempts browser | one source |
| SMTP failure (notifier) | tenacity x3, then leave `digest_sent_at` NULL — next day's digest will include them | no email today, no data loss |
| `consecutive_failures >= 7` | Auto-set `enabled=false`, require manual review | one source |

---

## 9. Downstream Module Integration

### 9.1 Pipeline view

```
collector       ai_processor     strategy_emitter   backtester      reporter
(this)          (Module 2)       (Module 3)         (Module 4)      (Module 5)
   │                │                   │                 │              │
   06:00            07:00               on-demand         weekly         monthly
   │                │                   │                 │              │
   INSERT           SELECT WHERE        SELECT WHERE      SELECT WHERE   SELECT WHERE
   articles         ai_processed=NULL   strategy_id=∅     backtest_id=∅  report_id=∅
   digest_sent=t    SET ai_processed    SET strategy_id   SET backtest   SET report_id
```

### 9.2 Protocol contracts (`future/interfaces.py`)

```python
class ArticleProcessor(Protocol):       # Module 2
    def process(self, article_id: UUID) -> "AiResult": ...

class AiResult(Protocol):
    summary: str
    topics: list[str]
    sentiment: float
    candidate_strategy_signals: list[dict]

class StrategyEmitter(Protocol):        # Module 3
    def emit(self, ai_result: AiResult) -> UUID | None: ...

class Backtester(Protocol):             # Module 4
    def run(self, strategy_id: UUID) -> UUID: ...

class Reporter(Protocol):               # Module 5
    def render(self, backtest_id: UUID) -> bytes: ...
```

These are documentation + type checks — no runtime use in this module.

### 9.3 Coupling rules

- `pipeline/*` entry points **do not import each other**. Shared logic lives in `core/`.
- New module = new file in `pipeline/` + new launchd plist + new config section. **This module's code is untouched.**
- All inter-module communication goes through Postgres columns.

### 9.4 Config structure ready for new modules

```yaml
collector: { enabled: true,  ... }
notifier:  { enabled: true,  ... }
ai_processor: { enabled: false, llm_provider: anthropic, model: claude-sonnet-4-6 }
backtester:   { enabled: false, engine: vectorbt }
reporter:     { enabled: false, format: pdf }
```

### 9.5 Future-path notes (not built now)

- **Redis / RabbitMQ**: introduce only if Postgres `LISTEN/NOTIFY` becomes insufficient (event-driven rather than polled).
- **Repo split**: if a downstream module pulls in large dependencies (e.g. backtester + numba + cuda), split into its own repo sharing the Postgres instance.
- **Airflow / Prefect**: introduce only when pipeline has >5 cross-module steps with complex dependencies.

---

## 10. Testing Strategy

### 10.1 Pyramid

| Tier | Count | Scope |
|---|---|---|
| Unit | ~80 | Adapter `parse()`, fetcher branches, template rendering |
| Integration | ~20 | Real Postgres (`pytest-postgresql`), recorded HTTP (`pytest-recording`) |
| E2E | ~5 | Real SMTP to mailhog, real Postgres, one real RSS source |

### 10.2 Adapter test pattern

Every adapter splits IO from parsing:
```python
class RssAdapter:
    def fetch(self, state):
        raw = self.fetcher.get(self.url, state)
        return self.parse(raw.body)
    def parse(self, body: bytes) -> list[RawArticle]: ...
```

Unit tests target `parse()` only. Each adapter has ≥5 fixtures in `tests/fixtures/`: normal day, empty feed, encoding edge cases, structure variation, emoji/CJK characters. Fixtures are committed to git.

### 10.3 Critical correctness tests

- `test_notifier_does_not_mark_sent_when_smtp_fails` — articles stay pending if SMTP errors
- `test_collector_dedups_across_runs` — two runs produce same article count
- `test_collector_isolates_source_failures` — one bad source does not affect others
- `test_etag_sends_if_none_match` — conditional request headers correct

### 10.4 Health checks (separate from CI)

`tests/health/` contains real-network tests run weekly via launchd. Each `enabled` source must return ≥1 item. Failures email separately with `[HEALTH]` prefix.

### 10.5 Coverage targets

| Module | Target | Reason |
|---|---|---|
| `adapters/*` | 95% | Parsing is fragile; fixtures make this cheap |
| `fetching/*` | 90% | Many branches in anti-block middleware |
| `pipeline/*` | 85% | Integration test territory |
| `notification/*` | 90% | Templates + SMTP |
| `future/interfaces.py` | n/a | Protocols have no runtime logic |
| **Overall** | **≥85%** | CI gate |

---

## 11. Open Questions / Risks

1. **Postgres deployment on Mac**: Postgres.app vs Docker vs Homebrew? Decision deferred to implementation plan.
2. **Source-specific quirks**: SSRN API may require API key; NBER endpoints undocumented; some sources have IP-based geofencing. Investigation per-source during adapter implementation.
3. **Gmail "less secure apps" / app password**: requires user to enable 2FA + app password. Document in setup README.
4. **Time zones**: `published_at` from sources varies; normalize to UTC at parse time, render local time in email.
5. **First-run bootstrapping**: an empty database hitting a source will return up to N current items. First digest may be large — handle by either (a) marking everything `digest_sent_at = now()` on first import or (b) limiting first digest to last 24h. Decision in plan.

---

## 12. Out-of-Scope (Explicit)

- Full-text article scraping
- LLM-based summarization
- Strategy DSL definition
- Backtesting engine
- PDF report rendering
- Mobile push (Telegram / Slack / SMS)
- Multi-user / web UI
- Proxy pool / residential proxies
- CAPTCHA solving

---

## 13. Acceptance Criteria

This module is "done" when:

1. `launchctl load` of both plists succeeds on a clean Mac
2. Running `python -m step2quant.pipeline.collector` once populates `articles` from ≥10 enabled sources
3. Running `python -m step2quant.pipeline.notifier` sends an email digest grouped by source
4. A second `collector` run within minutes does not insert any duplicate `(source_id, external_id)` rows (dedup works); any newly inserted rows reflect genuinely new items from the source
5. Killing the SMTP server mid-`notifier` does not advance `digest_sent_at`
6. Adding a new RSS source via YAML alone (no code change) works end-to-end
7. Test suite passes with ≥85% coverage
8. `future/interfaces.py` defines Protocols referenced in this doc

---

*End of design — proceed to implementation plan via `writing-plans` skill.*

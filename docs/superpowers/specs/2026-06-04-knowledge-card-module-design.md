# step2Quant — Knowledge Card + Daily Feed Console Design

**Date**: 2026-06-04
**Author**: brainstormed with Claude
**Status**: Draft — pending review
**Scope**: New interactive Web console (knowledge cards + daily article feed) + codegraph workflow docs

---

## 1. Context & Goals

### 1.1 Bigger picture

`step2Quant` is a personal pipeline turning **trading ideas → executable strategies**. Module 1
(the existing codebase) collects daily trading-idea articles into a Postgres `articles` ledger and
emails a digest. The pipeline is **headless** today: CLI jobs + email, no web UI.

This design adds the **first interactive surface** to the project: a Web console with two concerns:

1. **Knowledge cards** — a manually-authored financial knowledge base with a fixed three-level
   taxonomy (领域 → 主题 → 卡片). Cards may reference collected articles and link to executable
   strategies.
2. **Daily feed** — a read-only browser over the articles the pipeline collects each day, with a
   one-click bridge to attach an article to a knowledge card.

It also documents a **codegraph-assisted workflow** in a new `CLAUDE.md`.

### 1.2 Scope

**In scope (now):**
- Three-level knowledge taxonomy: domains → topics → cards.
- Card model: unified Markdown body + optional structured JSONB fields; `card_type` of
  `basic` | `strategy`.
- Card ↔ article many-to-many links (cards cite collected articles as evidence/source).
- Card ↔ strategy optional link (`knowledge_cards.strategy_id`), with **read-only** display of that
  strategy's backtest metrics.
- FastAPI JSON API (`step2quant.web`) with `knowledge` (full CRUD) + `feed` (read-only) routers.
- Vue 3 + Vite SPA: knowledge browser/editor/search + daily feed browse/filter/link.
- Single FastAPI process serves both the JSON API and the built frontend static assets.
- New `CLAUDE.md` documenting project tour, coupling rules, and the codegraph CLI workflow.
- One Alembic migration creating the 4 new tables and the `strategy_id` column.

**Out of scope (later, not built now):**
- Auto-generating cards from articles via AI (Module 2 territory).
- Article-level user flags / favorites / read state (no `article_flags` table).
- Writing any pipeline state column (`digest_sent_at`, `ai_processed_at`, …) from the web layer.
- Authentication / multi-user (single local user).
- Editing strategies, backtests, or reports from the web layer (read-only view only).
- Registering the codegraph MCP server (CLI workflow only; MCP install left to the user).
- Full-text search engine (Postgres `ILIKE` is sufficient for v1).

### 1.3 Non-functional requirements

| Requirement | Decision |
|---|---|
| Language / runtime | Python 3.12+ (backend), Node + Vite (frontend build only) |
| State store | Postgres (existing local instance), shared via `core/` |
| Backend framework | FastAPI (JSON API) |
| Frontend | Vue 3 + Vite SPA, `vue-router`, `markdown-it`; no Pinia for v1 |
| Serving | Single FastAPI process: `/api/*` JSON + `StaticFiles` for built SPA |
| Coupling | Web layer depends on `core/` only; reads `articles`/`sources` read-only; never imports `pipeline/` and never writes pipeline state columns |
| Taxonomy | Fixed three levels: domain → topic → card (no recursive tree) |
| Card schema | One `knowledge_cards` table; strategy specifics in JSONB `structured` |
| Search | Postgres `ILIKE` over title + body for v1 |

---

## 2. Architecture

The existing `pipeline/*.py` modules are **batch jobs** that never import each other and communicate
only through Postgres columns. The knowledge console is a **long-running interactive web service**,
not a pipeline stage — so it does NOT live in `pipeline/`.

It is a new top-level backend package plus a frontend app at the repo root:

```
src/step2quant/web/         # backend (FastAPI), depends on core/ only
├── repository.py           # pure DB queries (knowledge CRUD/search + read-only feed)
├── schemas.py              # Pydantic request/response models
├── service.py              # business logic (slug gen, validation, linking)
├── api.py                  # FastAPI app + routers (knowledge + feed) + StaticFiles mount
└── __main__.py             # uvicorn entrypoint: python -m step2quant.web

frontend/                   # Vue 3 + Vite SPA (own package.json), built to static assets
```

**Why a new `web` package (not `knowledge`)?** The console serves two concerns — knowledge-card CRUD
and the read-only daily feed — so the broader `web` name fits. Routes are grouped as `knowledge` and
`feed`.

**Coupling rule (extends `future/README.md`):**
> Web/service modules import `core/` only — never `pipeline/`, and vice versa. The web layer reads
> `articles`/`sources` read-only and must not write pipeline-owned state columns
> (`digest_sent_at`, `ai_processed_at`, `strategy_id` on `articles`, etc.).

### 2.1 Process / serving model

- **Dev**: Vite dev server (frontend) proxies `/api/*` to the FastAPI process (`uvicorn`).
- **Prod**: `vite build` emits static assets; FastAPI mounts them via `StaticFiles` so a single
  process serves both API and SPA. Launch with `python -m step2quant.web`.

---

## 3. Data Model

Four new tables + one new column, all added to `core/models.py` (keeps every SQLAlchemy model in one
place so Alembic autogenerate discovers them). All UUID PKs, `created_at` server-default, mirroring
existing models.

### 3.1 `knowledge_domains` (level 1 — 领域)

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | PK |
| `slug` | String(64) | unique, not null |
| `name` | String(128) | not null |
| `description` | Text | nullable |
| `sort_order` | Integer | default 0 |
| `created_at` | DateTime(tz) | server default now |

Examples: `基础知识`, `经典策略`.

### 3.2 `knowledge_topics` (level 2 — 主题)

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | PK |
| `domain_id` | UUID | FK → `knowledge_domains.id`, not null |
| `slug` | String(64) | not null |
| `name` | String(128) | not null |
| `description` | Text | nullable |
| `sort_order` | Integer | default 0 |
| `created_at` | DateTime(tz) | server default now |

Unique constraint `(domain_id, slug)`. Examples: `基础知识 → 期权希腊字母`, `经典策略 → 趋势跟踪`.

### 3.3 `knowledge_cards` (level 3 — 卡片)

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | PK |
| `topic_id` | UUID | FK → `knowledge_topics.id`, not null |
| `slug` | String(64) | not null |
| `title` | Text | not null |
| `body_md` | Text | not null — Markdown source |
| `card_type` | Enum(`basic`, `strategy`) | default `basic` |
| `structured` | JSONB | default `{}` |
| `strategy_id` | UUID | FK → `strategies.id`, **nullable** |
| `sort_order` | Integer | default 0 |
| `created_at` | DateTime(tz) | server default now |
| `updated_at` | DateTime(tz) | server default now, on update now |

Unique constraint `(topic_id, slug)`.

- `card_type` shares one table but lets the UI render a strategy card's structured block and supports
  filtering by type.
- `structured` holds **human-written, convention-only** (not DB-enforced) fields for strategy cards:
  `instruments`, `market`, `timeframe`, `entry_rules`, `exit_rules`, `risk`, `indicators`. Basic
  cards leave it `{}`.
- `strategy_id` optionally links the card to an executable `strategies` row. **Distinct purposes**:
  `structured` is the narrative the human wrote; the linked `strategies.spec` is the machine-executable
  spec (produced later by Module 3). The card detail page shows that strategy's backtest metrics
  read-only.

### 3.4 `card_article_links` (card ↔ articles, many-to-many)

| Column | Type | Notes |
|---|---|---|
| `card_id` | UUID | FK → `knowledge_cards.id` |
| `article_id` | UUID | FK → `articles.id` |
| `note` | Text | nullable — why this article backs the card |
| | | PK `(card_id, article_id)` |

### 3.5 Daily feed — no new tables

The feed reads the existing `articles` and `sources` tables **read-only**. No schema changes; the
only write path the feed exposes is creating/removing `card_article_links` rows.

---

## 4. Backend API (FastAPI JSON)

`src/step2quant/web/`, layered as repository → service → api. Two routers under `/api`.

### 4.1 Knowledge router (full CRUD)

| Method + path | Purpose |
|---|---|
| `GET/POST /api/domains`, `PATCH/DELETE /api/domains/{id}` | Domain CRUD |
| `GET/POST /api/topics`, `PATCH/DELETE /api/topics/{id}` | Topic CRUD |
| `GET /api/domains/{slug}/topics` | Topics under a domain (tree nav) |
| `GET/POST /api/cards`, `PATCH/DELETE /api/cards/{id}` | Card CRUD |
| `GET /api/topics/{id}/cards` | Cards under a topic |
| `GET /api/cards/{id}` | Card + body + linked articles + linked strategy's backtest metrics (read-only) |
| `POST/DELETE /api/cards/{id}/articles` | Add/remove `card_article_links` |
| `PUT /api/cards/{id}/strategy` | Attach/detach `strategy_id` |
| `GET /api/search?q=` | `ILIKE` over card title + body |

### 4.2 Feed router (read-only over articles/sources, + link bridge)

| Method + path | Purpose |
|---|---|
| `GET /api/feed/articles?date=&source=&q=&limit=&offset=` | Browse collected articles, filterable by date / source / keyword, paginated |
| `GET /api/feed/articles/{id}` | Single article detail |
| `GET /api/feed/sources` | Source list (for filter UI) |

The "attach to card" / "create card citing this article" actions reuse the knowledge router's
`POST /api/cards` and `POST /api/cards/{id}/articles`.

### 4.3 Error handling

- `404` — unknown id/slug.
- `409` — slug uniqueness conflict (`(domain_id, slug)`, `(topic_id, slug)`).
- `422` — Pydantic validation failure (FastAPI default).
- Standard FastAPI exception handlers; DB integrity errors mapped to `409`.

---

## 5. Frontend (Vue 3 + Vite)

Repo-root `frontend/` with its own `package.json`. Deps: `vue`, `vue-router`, `markdown-it`. Simple
component-local state for v1 (no Pinia).

**Knowledge views:**
- **Sidebar tree** — domain → topic navigation.
- **Card list** — cards within a topic.
- **Card detail** — rendered Markdown + strategy structured block + linked articles + linked
  strategy's backtest metrics (read-only).
- **Card editor** — Markdown textarea + structured-fields form (shown for `card_type = strategy`) +
  article-link picker + strategy attach control.
- **Global search** — title/body search.

**Daily feed view:**
- Article list browsable by date / source / keyword.
- Each row: title, source, published date, external link, digest-sent indicator.
- Per-row action: **attach to an existing card** or **create a new card citing this article** —
  reuses `card_article_links`. This is where the feed and knowledge base stitch together.

---

## 6. CLAUDE.md + codegraph workflow

New repo-root `CLAUDE.md` with two parts.

**(a) Project tour + coupling rules** — summarize the architecture and pin the rules: `pipeline/*`
never import each other; web/service modules depend on `core/` only; the web layer reads
`articles`/`sources` read-only and never writes pipeline state columns.

**(b) codegraph CLI workflow (mandatory)** — the codegraph CLI is installed
(`~/.local/bin/codegraph`) and the project is indexed (`.codegraph/codegraph.db`). The MCP server is
**not** registered, so the documented workflow uses the CLI via shell:

- Session start: `codegraph sync` to refresh the index.
- Locate a symbol: `codegraph query <symbol>`.
- **Before changing any existing symbol (required):** `codegraph callers <symbol>`,
  `codegraph callees <symbol>`, `codegraph impact <symbol>`.
- Before starting a task: `codegraph context "<task>"` to build context.
- After editing: `codegraph affected <files>` to find impacted tests.

A closing note documents the optional `codegraph install` step to enable native MCP tool calls
(out of scope for this change).

---

## 7. Migrations & Testing

**Migration** — one new Alembic revision creating `knowledge_domains`, `knowledge_topics`,
`knowledge_cards` (incl. `strategy_id` FK), and `card_article_links`, following the existing
`migrations/` conventions.

**Backend tests** — reuse the existing Postgres test fixtures:
- Repository/service unit tests (slug generation, uniqueness, linking).
- API tests via FastAPI `TestClient` (CRUD happy paths + `404`/`409`/`422`).
- Reuse existing pytest markers.

**Frontend tests** — YAGNI for v1: a single Vitest smoke test that the app mounts. Coverage focus
stays on the backend.

---

## 8. Build order (for the implementation plan)

1. Models + Alembic migration (4 tables + `strategy_id`).
2. `web` backend: repository → schemas → service → knowledge router (CRUD) + tests.
3. Feed router (read-only articles/sources + link endpoints) + tests.
4. FastAPI app assembly + `StaticFiles` mount + `__main__.py`.
5. Frontend scaffold (Vite + Vue + router) and `/api` proxy.
6. Knowledge views (tree, list, detail, editor, search).
7. Daily feed view + attach-to-card bridge.
8. `CLAUDE.md` (project tour + coupling rules + codegraph workflow).

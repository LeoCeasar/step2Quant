# CLAUDE.md — step2Quant

Personal pipeline: trading ideas → executable strategies. Postgres-backed, Python 3.12, `uv`.

## Architecture map

- `src/step2quant/core/` — shared building blocks: `models.py` (all SQLAlchemy models),
  `db.py` (engine + `session_scope`), `config.py` (`load_settings`), `logging.py`, `source_loader.py`.
- `src/step2quant/pipeline/` — batch jobs (`collector`, `notifier`). **Pipeline modules never import
  each other**; they communicate only through Postgres columns on `articles`.
- `src/step2quant/adapters/`, `fetching/` — source adapters and HTTP/browser fetchers.
- `src/step2quant/knowledge/` — shared knowledge-base domain: repository, service, errors,
  and the `step2quant-knowledge` CLI. Depends on `core/` only.
- `src/step2quant/web/` — interactive console (FastAPI JSON API + Vue SPA). Routers: `knowledge`
  (CRUD) and `feed` (read-only over `articles`/`sources`).
- `frontend/` — Vue 3 + Vite SPA, built to `frontend/dist/` and served by FastAPI in production.

## Coupling rules (must hold)

- `pipeline/*.py` must not import each other. Shared code lives in `core/`.
- `knowledge/` imports `core/` only. Both `web/` and the knowledge CLI import `core/` +
  `knowledge/`. `pipeline/` never imports `web`/`knowledge`.
- The web layer (`web/`) never imports `pipeline/`, and vice versa.
- The web layer reads `articles`/`sources` **read-only** and must never write pipeline-owned state
  columns (`digest_sent_at`, `ai_processed_at`, `articles.strategy_id`, etc.). Its only writes are
  to the `knowledge_*` tables and `card_article_links`.

## Commands

- Tests: `uv run pytest` · web suite: `uv run pytest tests/web/`
- Run console: `uv run python -m step2quant.web` (env `STEP2QUANT_WEB_HOST` / `STEP2QUANT_WEB_PORT`)
- Full stack (Docker): `docker compose up --build` (web + Postgres + mailpit) ·
  dev deps only: `docker compose up -d postgres mailpit`
- Pipeline jobs (Docker, on-demand): `docker compose --profile pipeline run --rm collector` /
  `notifier`. Scheduled prod runs live in `scripts/launchd/` (host, real secrets).
- Knowledge CLI: `uv run step2quant-knowledge import <dir>` ·
  `uv run step2quant-knowledge card add ...` · `uv run step2quant-knowledge type add ...`
- Frontend dev: `cd frontend && npm run dev` · build: `npm run build`
- Migrations: `uv run alembic upgrade head`

## Coding code of conduct (think BEFORE writing code)

Before writing any new code, stop and ask:

1. **Do I even need this code?** Is the behavior actually required now, or am I
   speculating about a future need? Don't build it until it's needed (YAGNI).
2. **Does code for this already exist?** Search the repo first — reuse an existing
   function, helper, or pattern instead of writing a parallel one. (`core/` holds the
   shared building blocks; check there before adding anything.)
3. **Can a standard library or framework function do this?** Prefer the language
   stdlib, SQLAlchemy, FastAPI, etc. over hand-rolled equivalents.
4. **Is this the simplest thing that works?** Favor the most straightforward solution;
   avoid extra abstraction, configuration, or generality "just in case" (KISS).

Only write new code once 1–4 have been answered. The best code is the code you didn't
have to write.

## codegraph workflow (REQUIRED before editing code)

The `codegraph` CLI is installed (`~/.local/bin/codegraph`) and this repo is indexed at
`.codegraph/codegraph.db`. Before reading or changing code, use it to understand structure and
blast radius. The MCP server is **not** registered, so use the CLI via the shell.

| When | Run |
|---|---|
| Start of a coding session | `codegraph sync` (refresh the index) |
| Find where a symbol lives | `codegraph query <symbol>` |
| **Before changing any existing function/method (required)** | `codegraph callers <symbol>` · `codegraph callees <symbol>` · `codegraph impact <symbol>` |
| Before starting a task | `codegraph context "<task description>"` |
| After editing source | `codegraph affected <changed files>` (find impacted tests) |

Rule of thumb: never modify an existing symbol without first running `codegraph callers` and
`codegraph impact` on it, and never start a non-trivial task without `codegraph context`.

> Optional: to call codegraph natively (without the shell), run `codegraph install` once to register
> its MCP server with Claude Code. Out of scope for normal work; the CLI workflow above is the default.

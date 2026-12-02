# step2Quant

Personal pipeline turning trading ideas → executable strategies. **Module 1** (this codebase) collects daily trading-idea sources into Postgres and emails a digest. Future modules (AI analysis, strategy extraction, backtest, report) integrate via the same `articles` table.

## Quick start

```bash
# 1. Clone + install
git clone <repo> step2Quant && cd step2Quant
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
uv run playwright install chromium

# 2. Start dev services (Postgres + mailpit) — app runs on the host
docker compose up -d postgres mailpit

# 3. Secrets
cp config/secrets.env.example config/secrets.env
# Edit config/secrets.env to add your real SMTP/Postgres credentials.
# Note: the seed file uses port 5433 (default Docker mapping may conflict on 5432).

# 4. Apply DB migrations
export STEP2QUANT_DB_URL='postgresql+psycopg://step2quant:step2quant_dev@localhost:5433/step2quant'
uv run alembic upgrade head

# 5. First run
uv run python -m step2quant.pipeline.collector --sources config/sources.yaml
uv run python -m step2quant.pipeline.notifier
# → open http://localhost:8025 to view the captured email
```

## Production install (macOS launchd)

```bash
./scripts/launchd/install.sh
```

Schedules:
- `com.step2quant.collector` daily 06:00
- `com.step2quant.summarizer` daily 06:30
- `com.step2quant.notifier` daily 07:00
- `com.step2quant.signals` every 30 minutes
- `com.step2quant.healthcheck` Sunday 09:00

Logs land in `~/Library/Logs/step2quant/`.

## Gmail / production SMTP

1. Enable 2FA on the sending Gmail account.
2. Create an app password: <https://myaccount.google.com/apppasswords>
3. Set in `config/secrets.env`:
   ```
   STEP2QUANT_SMTP_HOST=smtp.gmail.com
   STEP2QUANT_SMTP_PORT=587
   STEP2QUANT_SMTP_USER=<your-bot-gmail>
   STEP2QUANT_SMTP_PASS=<the 16-char app password>
   STEP2QUANT_SMTP_FROM=<your-bot-gmail>
   STEP2QUANT_SMTP_TO=<your inbox>
   ```
4. Override `config/settings.yaml` `email.host` / `port` accordingly.

## Adding a new source

Add an entry to `config/sources.yaml`:

```yaml
- slug: my_new_source
  name: My New Source
  adapter: rss
  url: https://example.com/feed.xml
  enabled: true
```

Available adapters: `rss`, `html_list`, `ssrn`, `playwright_html`. See `src/step2quant/adapters/` for params each accepts.

Next run picks it up automatically (collector calls `sync_sources_from_yaml`).

## Tests

```bash
uv run pytest                       # unit + integration
uv run pytest -m health             # weekly source liveness check
uv run pytest -m e2e                # end-to-end (needs running mailpit + Postgres)
```

## Web console

Interactive console for the financial knowledge base + daily article feed.

```bash
# Backend (serves JSON API; also serves the built SPA from frontend/dist if present)
uv run python -m step2quant.web        # http://127.0.0.1:8000

# Frontend dev (separate terminal; proxies /api to the backend)
cd frontend && npm install && npm run dev

# Production build (FastAPI then serves it as static files)
cd frontend && npm run build
```

## Research Workbench

The research workbench generates auditable Chinese investment research reports from
fresh external evidence. Local step2Quant articles, signal clusters, and knowledge
cards can be included as context, but they are not authoritative report evidence.
It combines:

- ai-berkshire-style Chinese value-investing report structure
- ai-hedge-fund-style investor persona viewpoints
- financial-services-style source citation and audit discipline

Run the API and frontend, then open `/research`. Generate Markdown first, then use
the report detail export buttons for DOCX or PPT.

```bash
uv run python -m step2quant.web
cd frontend && npm run dev
```

MVP output is Markdown with DOCX/PPT export buttons. Excel modeling and paid
data-provider integrations are future phases.

Implementation and verification details:

- `docs/plans/2026-06-25-research-workbench.md`
- `docs/plans/2026-06-25-research-workbench-test-plan.md`

### Run the whole console in Docker (all pages, one command)

The root `docker-compose.yml` builds a single image (multi-stage: Vite builds the
SPA → FastAPI serves both `/api` and the SPA at `/`) and brings up Postgres + the web
service. Migrations run automatically on container start.

```bash
docker compose up --build        # → http://localhost:8000  (all pages/features)
docker compose down              # stop (add -v to also drop the pg volume)
```

The web service uses Docker Compose 2.24 or later. It uses the container-network
Postgres and Mailpit settings and loads research API settings from
`config/secrets.env` when that optional file exists. For host-run backend/frontend
development, you can start just Postgres and Mailpit:
`docker compose up -d postgres mailpit`.

**Pipeline jobs** (`collector`/`signals`/`notifier`) live behind the `pipeline` profile, so they
do *not* start with `up`. They build a separate image that bundles Chromium for
browser-backed sources. Run them on demand as one-shot containers:

```bash
docker compose --profile pipeline run --rm collector   # fetch sources → articles
STEP2QUANT_AI_ENABLED=true STEP2QUANT_OPENAI_API_KEY=... STEP2QUANT_AI_MODEL=... \
  STEP2QUANT_AI_API_STYLE=chat_completions \
  docker compose --profile pipeline run --rm summarizer # Chinese summaries for daily feed
STEP2QUANT_AI_ENABLED=true STEP2QUANT_OPENAI_API_KEY=... STEP2QUANT_AI_MODEL=... \
  STEP2QUANT_AI_API_STYLE=chat_completions \
  docker compose --profile pipeline run --rm signals    # score/analyze/cluster articles
docker compose --profile pipeline run --rm notifier     # email digest → http://localhost:8025 (mailpit)
```

Set `STEP2QUANT_AI_API_STYLE=chat_completions` for OpenAI-compatible providers
that do not support the Responses API structured-output format. The default is
`responses` for the official OpenAI Responses API.

> **Run-mode boundary:** this compose profile is for on-demand dev/test runs
> (mail → mailpit). Scheduled production runs use `scripts/launchd/*.plist` on the
> host with `config/secrets.env` (real SMTP/proxy). Same jobs, different context.

Knowledge taxonomy is three levels: domain → topic → card. Cards carry Markdown bodies plus optional
structured JSON (for strategy cards), can cite collected articles, and can link to a `strategies` row
to display its backtests read-only.

## Knowledge CLI

Author the knowledge base from the command line (`step2quant-knowledge`, reads
`STEP2QUANT_DB_URL`).

```bash
# Batch import a Markdown tree (idempotent upsert; never deletes)
uv run step2quant-knowledge import knowledge/
uv run step2quant-knowledge export knowledge/

# Single-add + listing
uv run step2quant-knowledge domain add --name 量化基础
uv run step2quant-knowledge topic  add --domain 量化基础 --name 因子模型
uv run step2quant-knowledge card   add --domain 量化基础 --topic 因子模型 --title 动量因子 --body-file note.md
uv run step2quant-knowledge type   add --slug concept --name Concept
uv run step2quant-knowledge card   list --domain 量化基础 --topic 因子模型
```

Markdown tree layout: directories are the taxonomy, one `.md` per card.

```text
knowledge/
  量化基础/            # domain  (optional _domain.yaml: name/slug/description/sort_order)
    因子模型/          # topic   (optional _topic.yaml)
      动量因子.md       # card: YAML frontmatter + Markdown body
```

Card frontmatter supports `title`, `slug`, `card_type`, `structured`, and `sort_order`.
`card_type` must already exist; run `type add` first. `import` fails fast on an unknown type.
Card bodies are Markdown text; absolute-URL images render in the web console, local file attachments
are out of scope.

## Architecture

See `docs/superpowers/specs/2026-06-01-subscription-module-design.md` for the full design.

Three-stage event-driven pipeline. `articles` table is the central ledger; each downstream module owns one nullable column (`digest_sent_at` here, `ai_processed_at` for Module 2, etc.). Downstream modules consume the same table via their own state columns — see `src/step2quant/future/README.md`.

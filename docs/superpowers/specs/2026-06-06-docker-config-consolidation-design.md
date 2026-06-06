# Docker & config consolidation — design

**Date:** 2026-06-06
**Status:** Approved, pending implementation

## Problem

After dockerizing the web console and pipeline jobs, three overlaps exist in the
build/run/config layer (none are bugs; all are maintainability risks):

1. **Two compose files duplicate infra.** `docker-compose.yml` (full stack) and
   `scripts/dev/docker-compose.yml` (infra-only) both define `postgres` + `mailpit`
   verbatim — same image, ports `5433/1025/8025`, same credentials. They are mutually
   exclusive (port collision) and must be kept in sync by hand.
2. **Container env is restated.** `STEP2QUANT_DB_URL` / `STEP2QUANT_SMTP_*` are repeated
   across the `web`/`collector`/`notifier` services, and partially mirror
   `config/secrets.env(.example)`.
3. **Two ways to run the same jobs.** `scripts/launchd/*.plist` (scheduled host runs)
   and the compose `pipeline` profile (on-demand container runs) both invoke
   `collector`/`notifier`. The boundary between them is undocumented.

## Non-goals / YAGNI

- **No shared/extra env file.** Container values (`postgres:5432`, `mailpit:1025`) and
  host values (`localhost:5433`, real SMTP/proxy) genuinely differ by network context,
  so a shared env file would not remove real duplication. Rejected.
- **No build-time URL interpolation** (e.g. composing `DB_URL` from `POSTGRES_*`). Not
  worth the indirection for a personal project.
- **No change to job code, entrypoints, or the launchd scheduling.** (c) is a
  documentation/clarity fix, not a behavior change.

## Decision: Approach 1 — single compose + inline anchored env + documented job split

### (a) One compose file as the single source of truth

- **Delete** `scripts/dev/docker-compose.yml`. The root `docker-compose.yml` becomes the
  only compose file; `postgres` + `mailpit` are defined exactly once.
- **Dev (infra-only) workflow** uses service selection instead of a separate file:
  `docker compose up -d postgres mailpit`, then run the app on the host
  (`uv run python -m step2quant.web`, `cd frontend && npm run dev`).
- **Full stack:** `docker compose up --build` → http://localhost:8000.
- **Pipeline jobs:** `docker compose --profile pipeline run --rm collector|notifier`
  (unchanged).

### (b) Container env stays inline, deduplicated with a YAML anchor — no new file

- Add a top-level extension anchor holding the env shared by the app services:

  ```yaml
  x-common-env: &common_env
    STEP2QUANT_DB_URL: postgresql+psycopg://step2quant:step2quant_dev@postgres:5432/step2quant
    STEP2QUANT_SMTP_HOST: mailpit
    STEP2QUANT_SMTP_PORT: "1025"
    STEP2QUANT_SMTP_FROM: step2quant-bot@local
    STEP2QUANT_SMTP_TO: rrong0816@gmail.com
  ```

- Each app service merges it and adds only its own keys:

  ```yaml
  environment:
    <<: *common_env
    STEP2QUANT_WEB_HOST: 0.0.0.0      # web
    STEP2QUANT_WEB_PORT: "8000"       # web
    # collector adds: STEP2QUANT_BROWSER_NO_SANDBOX: "1"
  ```

  The existing standalone `*db_url` anchor is folded into `&common_env`.
- `config/settings.yaml` + `config/sources.yaml` remain the shared, non-secret config —
  baked into the image and read directly by both host and container runs. No duplication.
- `config/secrets.env(.example)` is scoped to **host-run + launchd only** (its
  `localhost:5433` DB URL and real SMTP/proxy are not container-valid). It stays excluded
  from the image via `.dockerignore`.
- Add a compose comment documenting this split and the escape hatch: to point a container
  at real SMTP, override per-run with `-e STEP2QUANT_SMTP_*`.

**Fallback:** if the installed Docker Compose does not honour YAML merge keys (`<<`),
fall back to repeating the env block explicitly per service (verified via
`docker compose config`).

### (c) Document the launchd vs compose boundary (delete nothing)

State the rule in README and a compose comment:

- **launchd** (`scripts/launchd/`) — scheduled **production** runs on the host Mac; uses
  `config/secrets.env` (real SMTP/proxy). Owns the daily cron-style schedule.
- **compose `pipeline` profile** — **on-demand dev/test** runs in containers; uses the
  compose inline env (→ mailpit). For manual fetch/digest checks.

## Files touched

| File | Change |
|---|---|
| `scripts/dev/docker-compose.yml` | **Deleted** |
| `docker-compose.yml` | Add `x-common-env` anchor; services merge it; add boundary/escape-hatch comments |
| `README.md` | Quick start: `scripts/dev/...` → `docker compose up -d postgres mailpit`; clarify launchd vs compose in the web/docker section |
| `CLAUDE.md` | Commands section: single compose file + the two run-contexts |

No source code, migrations, or job entrypoints change.

## Verification

1. `docker compose config` — anchors expand; each service shows the correct merged env.
2. `docker compose up -d postgres mailpit` — only those two start (dev infra path).
3. `docker compose up --build` — full stack; http://localhost:8000 serves all pages.
4. `docker compose --profile pipeline run --rm notifier` — runs to exit 0.
5. `grep -rn "scripts/dev" .` (excluding `.git`) — no remaining references.

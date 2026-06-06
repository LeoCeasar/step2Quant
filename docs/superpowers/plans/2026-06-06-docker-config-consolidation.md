# Docker & Config Consolidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Collapse the two compose files into one source of truth, deduplicate container env with a YAML anchor (no new env file), and document the launchd-vs-compose job boundary.

**Architecture:** Single root `docker-compose.yml`; dev infra-only runs via service selection (`docker compose up -d postgres mailpit`) instead of a second file. Shared container env lives in one `x-common-env` anchor merged into the app services. `config/secrets.env` stays host/launchd-only; `config/settings.yaml`/`sources.yaml` stay the shared non-secret config baked into the image.

**Tech Stack:** Docker Compose v2, YAML anchors + merge keys, Markdown docs.

**Branch:** `docker-setup` (already checked out; the spec is committed there).

**Note on starting state:** The prior dockerization (`Dockerfile`, `docker-compose.yml`, `docker-entrypoint.sh`, `.dockerignore`, `src/step2quant/fetching/browser.py`, `src/step2quant/web/api.py`, `README.md`) is **uncommitted** in the working tree. Task 1 commits that baseline so the consolidation lands as a clean diff on top.

---

### Task 1: Commit the dockerization baseline

**Files:**
- Commit (already in tree): `Dockerfile`, `docker-compose.yml`, `docker-entrypoint.sh`, `.dockerignore`, `src/step2quant/fetching/browser.py`, `src/step2quant/web/api.py`, `README.md`

- [ ] **Step 1: Confirm you are on the branch and review what is staged-to-be**

Run: `git branch --show-current && git status --porcelain`
Expected: branch is `docker-setup`; the files listed above appear as `??` (Dockerfile, docker-entrypoint.sh, .dockerignore) or ` M` (docker-compose.yml, browser.py, api.py, README.md).

- [ ] **Step 2: Sanity-check the tree builds config**

Run: `docker compose config -q && echo OK`
Expected: `OK` (no error).

- [ ] **Step 3: Commit the baseline**

```bash
git add Dockerfile docker-compose.yml docker-entrypoint.sh .dockerignore \
        src/step2quant/fetching/browser.py src/step2quant/web/api.py README.md
git commit -m "feat(docker): containerize web console + pipeline jobs

Multi-stage Dockerfile (web + pipeline targets), full-stack compose,
auto-migrating entrypoint, SPA history-mode fallback, opt-in chromium
--no-sandbox for in-container runs.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

- [ ] **Step 4: Verify the working tree is clean except untracked plans/specs**

Run: `git status --porcelain`
Expected: empty, or only `docs/superpowers/plans/...` (this plan) listed as untracked.

---

### Task 2: Make `docker-compose.yml` the single source — delete `scripts/dev/`

**Files:**
- Delete: `scripts/dev/docker-compose.yml`
- Modify: `README.md` (replace `scripts/dev/...` references)

- [ ] **Step 1: Find every reference to the dev compose file**

Run: `grep -rn "scripts/dev" . --include='*.md' --include='*.sh' --include='*.yml' --include='*.toml' | grep -v '.git/'`
Expected: matches in `README.md` (at least the quick-start `docker compose -f scripts/dev/docker-compose.yml up -d` line and the web/docker section note). Note each file:line so none are missed.

- [ ] **Step 2: Delete the dev compose file**

Run: `git rm scripts/dev/docker-compose.yml`
Expected: `rm 'scripts/dev/docker-compose.yml'`. (The `scripts/dev/` directory becomes empty and drops out of git.)

- [ ] **Step 3: Update the README quick-start step**

In `README.md`, replace the dev-services line:

```bash
# 2. Start dev services (Postgres + mailpit)
docker compose -f scripts/dev/docker-compose.yml up -d
```

with:

```bash
# 2. Start dev services (Postgres + mailpit) — app runs on the host
docker compose up -d postgres mailpit
```

- [ ] **Step 4: Update the web/docker section note**

In `README.md`, find the sentence in the "Run the whole console in Docker" subsection that reads:

```
For infra-only dev deps (host-run
backend/frontend), keep using `scripts/dev/docker-compose.yml`.
```

Replace it with:

```
For infra-only dev deps (host-run backend/frontend), start just those services:
`docker compose up -d postgres mailpit`.
```

- [ ] **Step 5: Verify no `scripts/dev` references remain**

Run: `grep -rn "scripts/dev" . --include='*.md' --include='*.sh' --include='*.yml' --include='*.toml' | grep -v '.git/'`
Expected: no output.

- [ ] **Step 6: Verify the dev infra-only path works from the single file**

Run: `docker compose up -d postgres mailpit && docker compose ps --format '{{.Service}}\t{{.Status}}'`
Expected: only `postgres` and `mailpit` listed, both `Up`/healthy; `web` is NOT started. Then `docker compose down`.

- [ ] **Step 7: Commit**

```bash
git add README.md
git commit -m "refactor(docker): single compose file; dev infra via service selection

Drop scripts/dev/docker-compose.yml — duplicated postgres+mailpit. Dev
infra-only is now 'docker compose up -d postgres mailpit'.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 3: Deduplicate container env with an `x-common-env` anchor

**Files:**
- Modify: `docker-compose.yml`

- [ ] **Step 1: Replace the `x-db-url` anchor with a shared `x-common-env` block**

In `docker-compose.yml`, replace the existing top-level anchor line:

```yaml
x-db-url: &db_url postgresql+psycopg://step2quant:step2quant_dev@postgres:5432/step2quant
```

with:

```yaml
# Container-network env shared by the app services (web/collector/notifier).
# Host-run + launchd use config/secrets.env instead (localhost:5433, real SMTP).
x-common-env: &common_env
  STEP2QUANT_DB_URL: postgresql+psycopg://step2quant:step2quant_dev@postgres:5432/step2quant
  STEP2QUANT_SMTP_HOST: mailpit
  STEP2QUANT_SMTP_PORT: "1025"
  STEP2QUANT_SMTP_FROM: step2quant-bot@local
  STEP2QUANT_SMTP_TO: rrong0816@gmail.com
```

- [ ] **Step 2: Merge the anchor into the `web` service env**

Replace the `web` service `environment:` block with:

```yaml
    environment:
      <<: *common_env
      STEP2QUANT_WEB_HOST: 0.0.0.0
      STEP2QUANT_WEB_PORT: "8000"
```

- [ ] **Step 3: Merge the anchor into the `collector` service env**

Replace the `collector` service `environment:` block with:

```yaml
    environment:
      <<: *common_env
      # Chromium runs as root in the container — needs --no-sandbox (set in browser.py via this flag).
      STEP2QUANT_BROWSER_NO_SANDBOX: "1"
      # Uncomment to fetch through a host proxy (e.g. Clash) to bypass GFW:
      # STEP2QUANT_HTTPS_PROXY: http://host.docker.internal:7890
```

- [ ] **Step 4: Merge the anchor into the `notifier` service env**

Replace the `notifier` service `environment:` block with:

```yaml
    environment:
      <<: *common_env
```

- [ ] **Step 5: Verify the anchor expands correctly (merge-key support check)**

Run: `docker compose config | grep -A6 -E 'web:|collector:|notifier:' | grep -E 'STEP2QUANT_(DB_URL|SMTP_HOST|WEB_HOST|BROWSER)'`
Expected: `STEP2QUANT_DB_URL` and `STEP2QUANT_SMTP_HOST: mailpit` appear under all three app services; `STEP2QUANT_WEB_HOST` only under web; `STEP2QUANT_BROWSER_NO_SANDBOX` only under collector.

**Fallback (only if `docker compose config` errors on `<<` or drops the merged keys):** abandon the merge key. Keep `x-common-env: &common_env {...}` but write each service's `environment:` as an explicit list of all its keys (DB_URL + SMTP for all three; web adds WEB_HOST/PORT; collector adds BROWSER_NO_SANDBOX). Re-run the Step 5 check until it passes.

- [ ] **Step 6: Full validation**

Run: `docker compose config -q && echo OK`
Expected: `OK`.

- [ ] **Step 7: Commit**

```bash
git add docker-compose.yml
git commit -m "refactor(docker): dedupe container env via x-common-env anchor

DB_URL + SMTP defined once, merged into web/collector/notifier. No new
env file; secrets.env stays host/launchd-only.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 4: Document the launchd-vs-compose job boundary

**Files:**
- Modify: `docker-compose.yml` (comment)
- Modify: `README.md` (web/docker section)
- Modify: `CLAUDE.md` (Commands section)

- [ ] **Step 1: Add a boundary comment above the pipeline services in `docker-compose.yml`**

Immediately before the `collector:` service (after the `# ---- Pipeline batch jobs ...` divider comment if present, otherwise add this divider), ensure this comment block is present:

```yaml
  # ---- Pipeline batch jobs (one-shot, profile-gated) -------------------------
  # Run modes for collector/notifier:
  #   - This compose profile = on-demand DEV/TEST runs in containers (-> mailpit).
  #   - scripts/launchd/*.plist = scheduled PRODUCTION runs on the host Mac,
  #     using config/secrets.env (real SMTP/proxy). See README "Web console".
```

- [ ] **Step 2: Add the boundary note to the README pipeline subsection**

In `README.md`, in the "Pipeline jobs" paragraph of the web/docker section, append after the two `docker compose --profile pipeline run` examples:

```
> **Run-mode boundary:** this compose profile is for on-demand dev/test runs
> (mail → mailpit). Scheduled production runs use `scripts/launchd/*.plist` on the
> host with `config/secrets.env` (real SMTP/proxy). Same jobs, different context.
```

- [ ] **Step 3: Add a Docker line to the CLAUDE.md Commands section**

In `CLAUDE.md`, under `## Commands`, add these bullets after the existing `Run console` bullet:

```
- Full stack (Docker): `docker compose up --build` (web + Postgres + mailpit) ·
  dev deps only: `docker compose up -d postgres mailpit`
- Pipeline jobs (Docker, on-demand): `docker compose --profile pipeline run --rm collector` /
  `notifier`. Scheduled prod runs live in `scripts/launchd/` (host, real secrets).
```

- [ ] **Step 4: Verify the docs render and reference the right paths**

Run: `grep -n "launchd" README.md CLAUDE.md docker-compose.yml`
Expected: the boundary note appears in all three files and points to `scripts/launchd`.

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml README.md CLAUDE.md
git commit -m "docs(docker): clarify launchd (prod) vs compose (dev) job boundary

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 5: Final end-to-end verification

**Files:** none (verification only)

- [ ] **Step 1: Single source of truth confirmed**

Run: `ls scripts/ && find . -name 'docker-compose*.yml' -not -path './.git/*'`
Expected: `scripts/` contains only `launchd/`; the only compose file is `./docker-compose.yml`.

- [ ] **Step 2: Full stack serves all pages**

Run:
```bash
docker compose up -d --build
until docker compose logs web 2>/dev/null | grep -q "Uvicorn running"; do sleep 2; done
for p in "/" "/feed" "/cards/new" "/api/domains"; do
  printf "%-14s -> %s\n" "$p" "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8000$p)"
done
```
Expected: all four return `200`.

- [ ] **Step 3: Pipeline job still runs in-container**

Run: `docker compose --profile pipeline run --rm notifier 2>&1 | tail -3`
Expected: a structured-log line with `"event": "notifier.sent"` or `"notifier.empty_digest_skipped"`, and exit code 0.

- [ ] **Step 4: Tear down**

Run: `docker compose down`
Expected: containers + network removed.

- [ ] **Step 5: Confirm clean git history**

Run: `git log --oneline -6`
Expected: the spec commit plus the Task 1–4 commits, in order, on `docker-setup`.

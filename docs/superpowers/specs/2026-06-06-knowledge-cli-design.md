# Knowledge CLI + dynamic card types — design

**Date:** 2026-06-06
**Status:** Approved, pending implementation

## Problem

Knowledge cards (领域 → 主题 → 卡片) can only be created one-at-a-time through the web
API. There is no CLI, no batch import, and the `card_type` vocabulary is a hardcoded
Postgres enum (`basic`/`strategy`). We want:

1. A **complete** `step2quant-knowledge` CLI: manage all three taxonomy levels + cards,
   single-add **and** batch import, plus the ability to add new card types.
2. **Batch authoring** from a Markdown-with-frontmatter directory tree.
3. **Dynamic `card_type`** — add a type without a per-type migration.

## Architecture (Approach 1)

Extract knowledge authoring into a new `src/step2quant/knowledge/` package that depends on
`core/` only. Both the web `knowledge` router and the new CLI are thin adapters over it —
no logic duplication.

**Coupling rules (amend `CLAUDE.md`):** `knowledge/` imports `core/` only; both `web/` and
the knowledge CLI import `core/` + `knowledge/`; `pipeline/` is unchanged and never imports
`web`/`knowledge`. The feed read-only browse (`list_sources`, `list_articles`) stays in
`web/`.

### `src/step2quant/knowledge/` package

- `repository.py` — knowledge-table CRUD moved from `web/repository.py`: domains, topics,
  cards, `card_article_links`, **card_types** (new), plus cross-reads it needs
  (`get_article` for link validation, `list_backtests_for_strategy` for card detail). Pure
  SQLAlchemy, `core/` only.
- `service.py` — moved from `web/service.py`: `slugify`, create/update domain/topic/card,
  link management, **card-type CRUD + validation**. Functions take **plain params** (not
  Pydantic), so the package has no web dependency.
- `errors.py` — `ConflictError` / `NotFoundError` moved here (generic domain errors).
- `cli.py` — the Click CLI adapter (below).

`web/api.py`'s knowledge router calls `knowledge.service` directly (fields spread from its
Pydantic payloads); exception handlers import errors from `knowledge.errors`;
`web/service.py` is removed. Known blast radius: 5 import sites + `tests/web/test_repository.py`
and `tests/web/test_service.py`.

## Data model: dynamic `card_type`

New table `knowledge_card_types` (matches existing table style):

| column | type | notes |
|---|---|---|
| `id` | UUID PK | `default uuid4` |
| `slug` | `String(64)` unique not null | the value stored in cards |
| `name` | `String(128)` not null | display name |
| `description` | `Text` null | |
| `sort_order` | `Integer` default 0 | |
| `created_at` | timestamptz `server_default now()` | |

`knowledge_cards.card_type`: **`Enum('basic','strategy')` → `String(64)` not null default
`'basic'`** (no FK; validated at the service layer against `knowledge_card_types`, keeping
the readable string and current query patterns).

The special `strategy` behavior (structured JSONB + `strategy_id` + backtest display) stays
keyed on the literal `"strategy"`. **Any new type is "basic-like"** (Markdown body, optional
freeform structured).

`schemas.py`: `CardType = Literal["basic","strategy"]` → `str`; add a `CardTypeOut` schema.
Validation moves into `knowledge.service` (unknown type → `ConflictError`/422).

### Migration

One Alembic revision:
1. Create `knowledge_card_types`.
2. Seed `basic` and `strategy`.
3. `ALTER TABLE knowledge_cards ALTER COLUMN card_type TYPE varchar(64) USING card_type::text`
   (preserve the `'basic'` default).
4. `DROP TYPE card_type` (the old enum).

Downgrade reverses (recreate enum, convert column back, drop the table).

## CLI: `step2quant-knowledge`

New console script `step2quant-knowledge = "step2quant.knowledge.cli:main"` (Click group;
`--db-url` from env `STEP2QUANT_DB_URL`, like the other CLIs).

| Command | Purpose |
|---|---|
| `import <dir>` | Sync a Markdown tree into the DB (upsert) |
| `export <dir>` | Write the DB knowledge base out as a Markdown tree (round-trip/backup) |
| `card add` | `--topic <slug|id> --title --type --body / --body-file --slug --structured <json> --sort` |
| `card list` | `[--topic <slug|id>]` |
| `card rm <id|slug>` | delete one card |
| `domain add` / `domain list` | `--name [--slug --description --sort]` |
| `topic add` / `topic list` | `--domain <slug> --name [...]` |
| `type add` / `type list` | `--slug --name [--description]` (the "新增类别" feature) |

### Markdown directory format

Hierarchy comes from the tree:
```
knowledge/
  量化基础/                 # domain  (dirname → name+slug; optional _domain.yaml overrides)
    因子模型/               # topic   (optional _topic.yaml overrides)
      动量因子.md           # card
```
Card file = YAML frontmatter + Markdown body:
```markdown
---
title: 动量因子          # default = filename stem
slug: momentum          # optional; default slugify(title)
card_type: concept      # default 'basic'
structured: { horizon: 12m }   # optional JSONB
sort_order: 0           # optional
---
# 动量因子
正文 Markdown…
```
- `_domain.yaml` / `_topic.yaml` are optional and only carry `name` / `slug` /
  `description` / `sort_order`.
- **Frontmatter parsing rule:** treat frontmatter as present only when the file's **first
  line is `---`**, and split at the **first closing `---`**; everything after is the body
  **verbatim**. So body content containing `---` (thematic breaks), tables, code fences, or
  `![](…)` is preserved exactly. Parsed with the existing `pyyaml` (`yaml.safe_load`); no
  new dependency.

### Rich content / assets (Approach A)

- Card body is **text only** (`body_md`). Referenced images/links are stored verbatim.
- **Absolute-URL** images render in the web (markdown-it). **Local file references** are
  stored verbatim but do not resolve — local binary asset hosting/import is **out of scope**
  for v1 (a future "import local assets to `/media`" extension).

### Import semantics (idempotent, mirrors `sync_sources_from_yaml`)

- **Upsert by slug within parent:** domain by `slug`; topic by `(domain, slug)`; card by
  `(topic, slug)`. Create if missing; update `name`/`description`/`sort` (domains/topics) or
  `title`/`body_md`/`card_type`/`structured`/`sort` (cards) when present.
- **Unknown `card_type` → fail fast** with a clear message ("unknown card_type 'X' — run
  `type add` first"). No silent auto-creation; the vocabulary stays controlled.
- **No deletions:** items removed from the tree are left in the DB (safe; `--prune` is
  future work).
- **One transaction:** the whole import runs in a single `session_scope` — all-or-nothing;
  on any error it rolls back and nothing is applied.
- Prints a summary: created/updated counts per level.

## Web / API / frontend

- **`GET /api/card-types`** (new, read-only) → `[{slug, name, description}]`. Type creation
  is **CLI-only** for v1; the web only lists.
- `web/api.py` knowledge router calls `knowledge.service`; errors from `knowledge.errors`;
  `web/service.py` removed.
- **Frontend `CardEditor.vue`:** replace the hardcoded `<option>basic/strategy` with options
  fetched from `GET /api/card-types`. The `structured` JSON editor keeps showing only for
  `card_type === 'strategy'`; new types are basic-like in the editor. Cards of any type
  render fine everywhere (body is Markdown).

## Testing

- `tests/knowledge/` (moved + new): `slugify`; upsert domain/topic/card; **card_type
  validated against the table** (unknown rejected); card-type CRUD.
- **CLI tests:** `import` a temp Markdown tree → assert rows; **re-import is idempotent**
  (updates, no dupes); unknown `card_type` → error; a card whose body contains `---` is
  preserved verbatim; `card`/`domain`/`topic`/`type add` smoke; `export` round-trip.
- **web tests:** update `tests/web/test_repository.py` + `test_service.py` to the new import
  paths; add a `GET /api/card-types` test.

## Verification

1. `uv run pytest` — all (non-`health`) tests pass.
2. Run the CLI against a small sample tree; confirm rows created and a re-import is
   idempotent (no duplicates, edits applied).
3. `type add` a new type, then `import` a card using it; confirm it lands and renders.
4. Web editor's type dropdown reflects `GET /api/card-types`.
5. `CLAUDE.md` coupling rules updated for the new `knowledge/` package.

## Out of scope (v1)

- Local binary asset import/hosting (Approach B).
- `--prune` deletion on import.
- Creating/editing card types from the web UI (CLI-only for now).
- Wiki-style `[[card]]` cross-links.

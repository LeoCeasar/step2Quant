# Subscription Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build step2Quant Module 1 — daily collection of trading-idea sources into Postgres and a grouped digest email — with reserved hook points for future AI / backtest / report modules.

**Architecture:** Event-driven three-stage pipeline. `collector` ingests via pluggable `SourceAdapter`s into a Postgres `articles` table; `notifier` reads pending rows and emails a Jinja2-rendered digest. Postgres acts as the inter-module bus — downstream modules consume the same `articles` table via their own state columns.

**Tech Stack:** Python 3.12, SQLAlchemy 2.0, Alembic, Pydantic Settings v2, httpx (HTTP/2), Playwright (fallback), feedparser, BeautifulSoup4, lxml, Jinja2, structlog, tenacity, pytest, pytest-postgresql, pytest-recording, mailpit (dev SMTP). Package manager: `uv`.

**Spec reference:** `docs/superpowers/specs/2026-06-01-subscription-module-design.md`

---

## File Structure

```
step2Quant/
├── pyproject.toml
├── uv.lock
├── .gitignore                                      (extend existing)
├── README.md                                       (new)
├── config/
│   ├── sources.yaml                                (seed 18 sources)
│   ├── settings.yaml
│   └── secrets.env.example                         (template, real one gitignored)
├── alembic.ini
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial.py
├── src/step2quant/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── logging.py
│   │   └── models.py
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── rss.py
│   │   ├── html_list.py
│   │   ├── ssrn.py
│   │   └── playwright_html.py
│   ├── fetching/
│   │   ├── __init__.py
│   │   ├── client.py
│   │   └── browser.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── collector.py
│   │   └── notifier.py
│   ├── notification/
│   │   ├── __init__.py
│   │   ├── email.py
│   │   ├── renderer.py
│   │   └── templates/
│   │       ├── digest.html.j2
│   │       └── digest.txt.j2
│   └── future/
│       ├── __init__.py
│       ├── interfaces.py
│       └── README.md
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── fixtures/                                   (RSS/HTML samples)
│   │   ├── rss_seeking_alpha.xml
│   │   ├── rss_empty.xml
│   │   ├── rss_no_pubdate.xml
│   │   ├── rss_cjk_emoji.xml
│   │   ├── html_kirk_report.html
│   │   ├── html_relative_urls.html
│   │   └── ssrn_finance.json
│   ├── adapters/
│   │   ├── test_rss.py
│   │   ├── test_html_list.py
│   │   └── test_ssrn.py
│   ├── fetching/
│   │   └── test_client.py
│   ├── notification/
│   │   ├── test_renderer.py
│   │   └── test_email.py
│   ├── pipeline/
│   │   ├── test_collector.py
│   │   └── test_notifier.py
│   └── health/
│       └── test_sources_alive.py
└── scripts/
    ├── launchd/
    │   ├── com.step2quant.collector.plist
    │   ├── com.step2quant.notifier.plist
    │   ├── com.step2quant.healthcheck.plist
    │   └── install.sh
    └── dev/
        └── docker-compose.yml                       (Postgres + mailpit)
```

---

## Task 1: Project initialization (uv, pyproject, src layout)

**Files:**
- Create: `pyproject.toml`
- Create: `src/step2quant/__init__.py`
- Modify: `.gitignore`

- [ ] **Step 1: Install uv (skip if already installed)**

```bash
which uv || curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version    # expect 0.4+ or later
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "step2quant"
version = "0.1.0"
description = "Trading-idea collection pipeline (Module 1 of step2Quant)"
requires-python = ">=3.12"
dependencies = [
  "sqlalchemy>=2.0",
  "alembic>=1.13",
  "psycopg[binary]>=3.2",
  "pydantic>=2.7",
  "pydantic-settings>=2.3",
  "httpx[http2]>=0.27",
  "feedparser>=6.0",
  "beautifulsoup4>=4.12",
  "lxml>=5.2",
  "playwright>=1.45",
  "playwright-stealth>=1.0.6",
  "jinja2>=3.1",
  "structlog>=24.1",
  "tenacity>=8.5",
  "pyyaml>=6.0",
  "click>=8.1",
]

[project.scripts]
step2quant-collector = "step2quant.pipeline.collector:main"
step2quant-notifier  = "step2quant.pipeline.notifier:main"

[dependency-groups]
dev = [
  "pytest>=8.2",
  "pytest-postgresql>=6.0",
  "pytest-recording>=0.13",
  "pytest-cov>=5.0",
  "vcrpy>=6.0",
  "ruff>=0.5",
  "mypy>=1.10",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/step2quant"]

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = [
  "e2e: end-to-end tests requiring real services",
  "health: real-network source health checks",
]
addopts = "-ra --strict-markers"

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]
```

- [ ] **Step 3: Create package init**

```python
# src/step2quant/__init__.py
__version__ = "0.1.0"
```

- [ ] **Step 4: Extend `.gitignore`**

Append to existing `.gitignore`:

```
# Python
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.coverage
htmlcov/
.mypy_cache/
.ruff_cache/

# secrets
config/secrets.env

# logs
*.log

# OS
.DS_Store
```

- [ ] **Step 5: Sync dependencies and verify**

```bash
uv sync
uv run python -c "import sqlalchemy, httpx, playwright, feedparser; print('OK')"
```
Expected output: `OK`

- [ ] **Step 6: Install playwright browser**

```bash
uv run playwright install chromium
```

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock .gitignore src/step2quant/__init__.py
git commit -m "feat: initialize uv project with dependencies and src layout"
```

---

## Task 2: Dev Postgres + mailpit via docker-compose

**Files:**
- Create: `scripts/dev/docker-compose.yml`
- Create: `config/secrets.env.example`

- [ ] **Step 1: Create docker-compose**

```yaml
# scripts/dev/docker-compose.yml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: step2quant
      POSTGRES_PASSWORD: step2quant_dev
      POSTGRES_DB: step2quant
    ports:
      - "5432:5432"
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U step2quant"]
      interval: 5s
      timeout: 5s
      retries: 5

  mailpit:
    image: axllent/mailpit:latest
    ports:
      - "1025:1025"    # SMTP
      - "8025:8025"    # Web UI for inspecting captured emails

volumes:
  pg_data:
```

- [ ] **Step 2: Create secrets template**

```bash
# config/secrets.env.example
# Copy to config/secrets.env and fill real values.
# The real file is gitignored.

STEP2QUANT_DB_URL=postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant

# SMTP — for production fill Gmail app password.
# For local dev mailpit accepts anything.
STEP2QUANT_SMTP_HOST=localhost
STEP2QUANT_SMTP_PORT=1025
STEP2QUANT_SMTP_USER=dev
STEP2QUANT_SMTP_PASS=dev
STEP2QUANT_SMTP_FROM=step2quant-bot@local
STEP2QUANT_SMTP_TO=rrong0816@gmail.com
```

- [ ] **Step 3: Start services and verify**

```bash
docker compose -f scripts/dev/docker-compose.yml up -d
docker compose -f scripts/dev/docker-compose.yml ps
```
Expected: both `postgres` and `mailpit` show `running (healthy)`.

```bash
psql postgresql://step2quant:step2quant_dev@localhost:5432/step2quant -c '\dt'
```
Expected: `Did not find any relations.` (DB exists, no tables yet).

- [ ] **Step 4: Copy secrets template**

```bash
cp config/secrets.env.example config/secrets.env
```

- [ ] **Step 5: Commit**

```bash
git add scripts/dev/docker-compose.yml config/secrets.env.example
git commit -m "feat: dev Postgres + mailpit via docker-compose"
```

---

## Task 3: Settings loader (Pydantic Settings + YAML)

**Files:**
- Create: `src/step2quant/core/__init__.py`
- Create: `src/step2quant/core/config.py`
- Create: `config/settings.yaml`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_config.py
from pathlib import Path
from step2quant.core.config import load_settings

def test_load_settings_merges_yaml_and_env(tmp_path, monkeypatch):
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text("""
collector:
  enabled: true
  max_per_source_per_run: 30
notifier:
  enabled: true
  max_per_digest: 200
  empty_digest_policy: skip
email:
  host: smtp.example.com
  port: 587
  from_addr: bot@example.com
  to_addr: me@example.com
fetch:
  min_delay: 3.0
  max_delay: 15.0
""")
    monkeypatch.setenv("STEP2QUANT_SMTP_USER", "user_from_env")
    monkeypatch.setenv("STEP2QUANT_SMTP_PASS", "pass_from_env")
    monkeypatch.setenv("STEP2QUANT_DB_URL", "postgresql+psycopg://x/y")

    s = load_settings(settings_file)
    assert s.collector.enabled is True
    assert s.notifier.max_per_digest == 200
    assert s.email.host == "smtp.example.com"
    assert s.email.username == "user_from_env"     # from env
    assert s.email.password == "pass_from_env"
    assert s.db_url == "postgresql+psycopg://x/y"
    assert s.fetch.min_delay == 3.0
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/test_config.py -v
```
Expected: `ModuleNotFoundError: No module named 'step2quant.core.config'`

- [ ] **Step 3: Implement core/__init__.py**

```python
# src/step2quant/core/__init__.py
```

- [ ] **Step 4: Implement config.py**

```python
# src/step2quant/core/config.py
from pathlib import Path
import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class CollectorSettings(BaseModel):
    enabled: bool = True
    max_per_source_per_run: int = 30
    global_concurrency: int = 4


class NotifierSettings(BaseModel):
    enabled: bool = True
    max_per_digest: int = 200
    empty_digest_policy: str = "skip"          # 'skip' | 'send'
    failure_digest_policy: str = "include"
    group_by: str = "source"
    alert_threshold: int = 3                    # consecutive_failures triggering [ALERT]


class EmailSettings(BaseModel):
    host: str
    port: int = 587
    from_addr: str
    to_addr: str
    subject_template: str = "step2Quant Daily — {date} · {count} new"
    username: str = ""                          # populated from env
    password: str = ""                          # populated from env


class FetchSettings(BaseModel):
    min_delay: float = 3.0
    max_delay: float = 15.0
    request_timeout: float = 30.0
    retry_attempts: int = 3


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="STEP2QUANT_",
        env_file=Path("config/secrets.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_url: str = "postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant"
    smtp_user: str = ""
    smtp_pass: str = ""

    collector: CollectorSettings = CollectorSettings()
    notifier: NotifierSettings = NotifierSettings()
    email: EmailSettings | None = None
    fetch: FetchSettings = FetchSettings()


def load_settings(yaml_path: Path = Path("config/settings.yaml")) -> Settings:
    raw = yaml.safe_load(yaml_path.read_text()) if yaml_path.exists() else {}
    settings = Settings(**raw)
    if settings.email is not None:
        settings.email.username = settings.smtp_user
        settings.email.password = settings.smtp_pass
    return settings
```

- [ ] **Step 5: Create real settings.yaml**

```yaml
# config/settings.yaml
collector:
  enabled: true
  max_per_source_per_run: 30
  global_concurrency: 4

notifier:
  enabled: true
  max_per_digest: 200
  empty_digest_policy: skip
  failure_digest_policy: include
  group_by: source
  alert_threshold: 3

email:
  host: localhost            # mailpit by default; override in env for prod
  port: 1025
  from_addr: step2quant-bot@local
  to_addr: rrong0816@gmail.com
  subject_template: "step2Quant Daily — {date} · {count} new"

fetch:
  min_delay: 3.0
  max_delay: 15.0
  request_timeout: 30.0
  retry_attempts: 3
```

- [ ] **Step 6: Create tests conftest and init**

```python
# tests/__init__.py
```

```python
# tests/conftest.py
from pathlib import Path
import pytest

FIXTURES = Path(__file__).parent / "fixtures"

@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES
```

- [ ] **Step 7: Run test, expect pass**

```bash
uv run pytest tests/test_config.py -v
```
Expected: 1 passed.

- [ ] **Step 8: Commit**

```bash
git add src/step2quant/core/__init__.py src/step2quant/core/config.py \
        config/settings.yaml tests/__init__.py tests/conftest.py tests/test_config.py
git commit -m "feat(core): pydantic settings loader merging yaml + env"
```

---

## Task 4: structlog setup

**Files:**
- Create: `src/step2quant/core/logging.py`
- Create: `tests/test_logging.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_logging.py
import json
import structlog
from step2quant.core.logging import configure_logging

def test_logging_outputs_json_lines(capsys):
    configure_logging()
    log = structlog.get_logger()
    log.info("test.event", source="seeking_alpha", count=5)
    captured = capsys.readouterr().out.strip()
    payload = json.loads(captured)
    assert payload["event"] == "test.event"
    assert payload["source"] == "seeking_alpha"
    assert payload["count"] == 5
    assert payload["level"] == "info"
    assert "timestamp" in payload
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/test_logging.py -v
```
Expected: ModuleNotFoundError.

- [ ] **Step 3: Implement logging.py**

```python
# src/step2quant/core/logging.py
import logging
import sys
import structlog


def configure_logging(level: str = "INFO") -> None:
    """Configure stdlib + structlog to emit JSON lines on stdout."""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, level.upper()),
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
```

- [ ] **Step 4: Run test, expect pass**

```bash
uv run pytest tests/test_logging.py -v
```
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/core/logging.py tests/test_logging.py
git commit -m "feat(core): structlog json-line configuration"
```

---

## Task 5: ORM models (Article, Source, DigestRun + downstream skeletons)

**Files:**
- Create: `src/step2quant/core/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_models.py
import uuid
from datetime import datetime, UTC
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from step2quant.core.models import Base, Article, Source, DigestRun, Strategy, Backtest, Report


def test_create_and_persist_models(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        src = Source(slug="ssrn", name="SSRN", adapter="ssrn", enabled=True)
        s.add(src); s.commit()
        art = Article(
            source_id=src.id,
            external_id="abc-123",
            url="https://example.com/a",
            title="Test paper",
            published_at=datetime.now(UTC),
            raw_meta={"author": "Doe"},
        )
        s.add(art); s.commit()
        assert isinstance(art.id, uuid.UUID)
        assert art.digest_sent_at is None
        assert art.ai_processed_at is None
        assert art.raw_meta == {"author": "Doe"}


def test_unique_constraint_on_source_external_id(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    from sqlalchemy.exc import IntegrityError
    import pytest
    with Session(engine) as s:
        src = Source(slug="a", name="A", adapter="rss")
        s.add(src); s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u1", title="t1"))
        s.commit()
        s.add(Article(source_id=src.id, external_id="x", url="u2", title="t2"))
        with pytest.raises(IntegrityError):
            s.commit()
```

- [ ] **Step 2: Add `postgresql` fixture in conftest**

Append to `tests/conftest.py`:

```python
from pytest_postgresql import factories

postgresql_proc = factories.postgresql_proc(port=None)
postgresql = factories.postgresql("postgresql_proc")
```

(`pytest-postgresql` spins up an isolated Postgres per test session.)

- [ ] **Step 3: Run test, expect failure**

```bash
uv run pytest tests/test_models.py -v
```
Expected: ImportError.

- [ ] **Step 4: Implement models.py**

```python
# src/step2quant/core/models.py
import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey, Index, Integer,
    String, Text, UniqueConstraint, func
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    adapter: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    prefers_browser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    etag: Mapped[str | None] = mapped_column(String(256), nullable=True)
    last_modified: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Strategy(Base):
    __tablename__ = "strategies"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    spec: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Backtest(Base):
    __tablename__ = "backtests"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True),
                                                          ForeignKey("strategies.id"), nullable=True)
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    backtest_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True),
                                                          ForeignKey("backtests.id"), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Article(Base):
    __tablename__ = "articles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    raw_meta: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)

    # Pipeline state columns — one per module
    digest_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    strategy_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    backtest_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("backtests.id"), nullable=True)
    report_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("reports.id"), nullable=True)

    source = relationship("Source")

    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_article_source_external"),
        Index("ix_articles_digest_pending", "digest_sent_at",
              postgresql_where="digest_sent_at IS NULL"),
        Index("ix_articles_source_published", "source_id", "published_at"),
    )


class DigestRun(Base):
    __tablename__ = "digest_runs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    article_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        Enum("success", "failed", "empty", name="digest_status"),
        nullable=False,
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/test_models.py -v
```
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/core/models.py tests/test_models.py tests/conftest.py
git commit -m "feat(core): ORM models with pipeline state columns + dedup constraint"
```

---

## Task 6: Alembic initial migration

**Files:**
- Create: `alembic.ini`
- Create: `migrations/env.py`
- Create: `migrations/script.py.mako`
- Create: `migrations/versions/001_initial.py`

- [ ] **Step 1: Initialize Alembic**

```bash
uv run alembic init --template generic migrations
```

This creates `alembic.ini` and `migrations/` skeleton. Verify both exist.

- [ ] **Step 2: Edit `alembic.ini` — set sqlalchemy.url to env**

Replace the `sqlalchemy.url` line (around line 60) with:

```ini
sqlalchemy.url =
```

(blank; we set programmatically in env.py)

- [ ] **Step 3: Edit `migrations/env.py`**

Replace the file contents:

```python
# migrations/env.py
import os
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

from step2quant.core.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

db_url = os.getenv("STEP2QUANT_DB_URL",
                   "postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant")
config.set_main_option("sqlalchemy.url", db_url)


def run_migrations_offline() -> None:
    context.configure(
        url=db_url, target_metadata=target_metadata,
        literal_binds=True, dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 4: Generate initial migration**

```bash
docker compose -f scripts/dev/docker-compose.yml up -d postgres
uv run alembic revision --autogenerate -m "initial schema" -r 001
```

Open the generated `migrations/versions/001_*.py`. Verify it contains `op.create_table('sources', ...)`, `articles`, `digest_runs`, `strategies`, `backtests`, `reports`, plus the partial index and unique constraint. Rename to `001_initial.py` if alembic appended a hash.

- [ ] **Step 5: Apply migration**

```bash
uv run alembic upgrade head
psql postgresql://step2quant:step2quant_dev@localhost:5432/step2quant -c '\dt'
```
Expected: lists `articles`, `sources`, `digest_runs`, `strategies`, `backtests`, `reports`, `alembic_version`.

- [ ] **Step 6: Verify partial index exists**

```bash
psql postgresql://step2quant:step2quant_dev@localhost:5432/step2quant \
  -c "\d articles" | grep ix_articles_digest_pending
```
Expected: a row mentioning the partial index `WHERE (digest_sent_at IS NULL)`.

- [ ] **Step 7: Commit**

```bash
git add alembic.ini migrations/
git commit -m "feat(db): alembic initial migration for all tables"
```

---

## Task 7: db.py — Session factory

**Files:**
- Create: `src/step2quant/core/db.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_db.py
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.core.models import Base, Source


def test_session_scope_commits_and_rolls_back(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)

    with session_scope(engine) as s:
        s.add(Source(slug="a", name="A", adapter="rss"))
    with session_scope(engine) as s:
        assert s.query(Source).filter_by(slug="a").one().name == "A"

    import pytest
    with pytest.raises(RuntimeError):
        with session_scope(engine) as s:
            s.add(Source(slug="b", name="B", adapter="rss"))
            raise RuntimeError("boom")
    with session_scope(engine) as s:
        assert s.query(Source).filter_by(slug="b").first() is None
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/test_db.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement db.py**

```python
# src/step2quant/core/db.py
from contextlib import contextmanager
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


def create_engine_from_url(url: str) -> Engine:
    return create_engine(url, future=True, pool_pre_ping=True)


@contextmanager
def session_scope(engine: Engine):
    """Transactional scope: commit on success, rollback on exception."""
    s = Session(engine)
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
```

- [ ] **Step 4: Run test, expect pass**

```bash
uv run pytest tests/test_db.py -v
```
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/core/db.py tests/test_db.py
git commit -m "feat(core): session_scope context manager"
```

---

## Task 8: Adapter base — Protocol, RawArticle DTO, SourceState

**Files:**
- Create: `src/step2quant/adapters/__init__.py`
- Create: `src/step2quant/adapters/base.py`
- Create: `tests/adapters/__init__.py`
- Create: `tests/adapters/test_base.py`

- [ ] **Step 1: Write failing test**

```python
# tests/adapters/test_base.py
from datetime import datetime, UTC
from step2quant.adapters.base import RawArticle, SourceState, SourceAdapter


def test_rawarticle_is_frozen_dataclass():
    a = RawArticle(
        external_id="x", url="u", title="t",
        published_at=datetime.now(UTC), raw_meta={"k": "v"},
    )
    import pytest
    with pytest.raises(Exception):
        a.title = "changed"


def test_sourcestate_defaults_all_none():
    s = SourceState()
    assert s.etag is None and s.last_modified is None and s.last_run_at is None


def test_protocol_can_be_satisfied():
    class Dummy:
        name = "dummy"
        def fetch(self, state): return []
    d: SourceAdapter = Dummy()
    assert d.name == "dummy"
    assert list(d.fetch(SourceState())) == []
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/adapters/test_base.py -v
```
Expected: ModuleNotFoundError.

- [ ] **Step 3: Implement adapters package and base.py**

```python
# src/step2quant/adapters/__init__.py
```

```python
# src/step2quant/adapters/base.py
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Protocol


@dataclass(frozen=True)
class RawArticle:
    external_id: str
    url: str
    title: str
    published_at: datetime | None = None
    raw_meta: dict = field(default_factory=dict)


@dataclass
class SourceState:
    etag: str | None = None
    last_modified: str | None = None
    last_run_at: datetime | None = None


class NeedsBrowser(Exception):
    """Fetcher signals that this URL should be retried via a real browser."""


class RateLimited(Exception):
    def __init__(self, retry_after: float | None = None):
        super().__init__(f"rate limited, retry_after={retry_after}")
        self.retry_after = retry_after


class SourceAdapter(Protocol):
    """Contract for source adapters. Implementations live in adapters/*.py."""
    name: str

    def fetch(self, state: SourceState) -> Iterable[RawArticle]: ...
```

- [ ] **Step 4: Init tests/adapters**

```python
# tests/adapters/__init__.py
```

- [ ] **Step 5: Run test, expect pass**

```bash
uv run pytest tests/adapters/test_base.py -v
```
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/adapters/__init__.py src/step2quant/adapters/base.py \
        tests/adapters/__init__.py tests/adapters/test_base.py
git commit -m "feat(adapters): SourceAdapter Protocol, RawArticle DTO, SourceState"
```

---

## Task 9: RSS adapter with fixture-driven tests

**Files:**
- Create: `src/step2quant/adapters/rss.py`
- Create: `tests/fixtures/rss_seeking_alpha.xml`
- Create: `tests/fixtures/rss_empty.xml`
- Create: `tests/fixtures/rss_no_pubdate.xml`
- Create: `tests/fixtures/rss_cjk_emoji.xml`
- Create: `tests/adapters/test_rss.py`

- [ ] **Step 1: Create fixtures**

`tests/fixtures/rss_seeking_alpha.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>Seeking Alpha</title>
  <link>https://seekingalpha.com</link>
  <description>Latest</description>
  <item>
    <title>Why I'm Bullish on TSLA</title>
    <link>https://seekingalpha.com/article/4691234</link>
    <guid isPermaLink="false">sa-4691234</guid>
    <pubDate>Mon, 01 Jun 2026 14:30:00 +0000</pubDate>
    <dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">John Doe</dc:creator>
    <category>Long Ideas</category>
  </item>
  <item>
    <title>Macro Outlook for Q3</title>
    <link>https://seekingalpha.com/article/4691235</link>
    <guid isPermaLink="false">sa-4691235</guid>
    <pubDate>Mon, 01 Jun 2026 13:00:00 +0000</pubDate>
    <dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">Jane Smith</dc:creator>
  </item>
</channel>
</rss>
```

`tests/fixtures/rss_empty.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel><title>Empty</title><link>http://e.com</link><description>None</description></channel>
</rss>
```

`tests/fixtures/rss_no_pubdate.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>No Date</title><link>http://nd.com</link><description>x</description>
  <item>
    <title>Untimed post</title>
    <link>https://nd.com/p/1</link>
    <guid isPermaLink="false">nd-1</guid>
  </item>
</channel>
</rss>
```

`tests/fixtures/rss_cjk_emoji.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>多语言 🌏</title><link>http://cjk.com</link><description>测试</description>
  <item>
    <title>中文标题 with emoji 🚀📈</title>
    <link>https://cjk.com/p/1</link>
    <guid isPermaLink="false">cjk-1</guid>
    <pubDate>Mon, 01 Jun 2026 10:00:00 +0000</pubDate>
  </item>
</channel>
</rss>
```

- [ ] **Step 2: Write failing test**

```python
# tests/adapters/test_rss.py
from datetime import datetime, UTC
from step2quant.adapters.rss import RssAdapter


def _load(fixtures_dir, name): return (fixtures_dir / name).read_bytes()


def test_rss_parses_two_items(fixtures_dir):
    body = _load(fixtures_dir, "rss_seeking_alpha.xml")
    items = list(RssAdapter("https://x").parse(body))
    assert len(items) == 2
    a = items[0]
    assert a.title == "Why I'm Bullish on TSLA"
    assert a.url == "https://seekingalpha.com/article/4691234"
    assert a.external_id == "sa-4691234"
    assert a.published_at == datetime(2026, 6, 1, 14, 30, tzinfo=UTC)
    assert a.raw_meta.get("author") == "John Doe"
    assert "Long Ideas" in a.raw_meta.get("categories", [])


def test_rss_empty(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_empty.xml")))
    assert items == []


def test_rss_missing_pubdate(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_no_pubdate.xml")))
    assert items[0].published_at is None


def test_rss_handles_cjk_and_emoji(fixtures_dir):
    items = list(RssAdapter("u").parse(_load(fixtures_dir, "rss_cjk_emoji.xml")))
    assert items[0].title == "中文标题 with emoji 🚀📈"


def test_rss_falls_back_to_link_when_no_guid():
    body = b"""<?xml version="1.0"?><rss><channel><item>
        <title>T</title><link>https://x.com/p/1</link>
        <pubDate>Mon, 01 Jun 2026 10:00:00 +0000</pubDate>
    </item></channel></rss>"""
    items = list(RssAdapter("u").parse(body))
    assert items[0].external_id == "https://x.com/p/1"
```

- [ ] **Step 3: Run test, expect failure**

```bash
uv run pytest tests/adapters/test_rss.py -v
```
Expected: ModuleNotFoundError.

- [ ] **Step 4: Implement rss.py**

```python
# src/step2quant/adapters/rss.py
from __future__ import annotations
from datetime import datetime, UTC
from typing import Iterable
import feedparser
from .base import RawArticle, SourceState


class RssAdapter:
    name = "rss"

    def __init__(self, url: str, **_):
        self.url = url

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        # Delegate to caller's fetch client in production via collector; for direct
        # use feedparser will handle HTTP itself. The collector overrides this path.
        parsed = feedparser.parse(self.url, etag=state.etag,
                                  modified=state.last_modified)
        return self._items_from_parsed(parsed)

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        parsed = feedparser.parse(body)
        return self._items_from_parsed(parsed)

    def _items_from_parsed(self, parsed) -> list[RawArticle]:
        out: list[RawArticle] = []
        for entry in parsed.entries:
            link = entry.get("link") or entry.get("id") or ""
            external_id = entry.get("id") or entry.get("guid") or link
            published = None
            if entry.get("published_parsed"):
                published = datetime(*entry.published_parsed[:6], tzinfo=UTC)
            elif entry.get("updated_parsed"):
                published = datetime(*entry.updated_parsed[:6], tzinfo=UTC)

            raw_meta: dict = {}
            if entry.get("author"):
                raw_meta["author"] = entry.author
            tags = [t["term"] for t in entry.get("tags", []) if t.get("term")]
            if tags:
                raw_meta["categories"] = tags
            if entry.get("summary"):
                raw_meta["summary"] = entry.summary

            out.append(RawArticle(
                external_id=str(external_id),
                url=link,
                title=entry.get("title", "(no title)"),
                published_at=published,
                raw_meta=raw_meta,
            ))
        return out
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/adapters/test_rss.py -v
```
Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/adapters/rss.py tests/fixtures/rss_*.xml tests/adapters/test_rss.py
git commit -m "feat(adapters): RSS adapter with fixture-driven parse tests"
```

---

## Task 10: HtmlList adapter (CSS-selector driven)

**Files:**
- Create: `src/step2quant/adapters/html_list.py`
- Create: `tests/fixtures/html_kirk_report.html`
- Create: `tests/fixtures/html_relative_urls.html`
- Create: `tests/adapters/test_html_list.py`

- [ ] **Step 1: Create fixtures**

`tests/fixtures/html_kirk_report.html`:

```html
<!doctype html>
<html><head><meta charset="utf-8"><title>Kirk Report</title></head>
<body>
  <article class="post">
    <h2 class="entry-title"><a href="https://thekirkreport.com/2026/06/01/post-a/">Post A</a></h2>
    <time class="published" datetime="2026-06-01T08:00:00Z">Jun 1, 2026</time>
  </article>
  <article class="post">
    <h2 class="entry-title"><a href="https://thekirkreport.com/2026/05/31/post-b/">Post B</a></h2>
    <time class="published" datetime="2026-05-31T14:00:00Z">May 31, 2026</time>
  </article>
</body></html>
```

`tests/fixtures/html_relative_urls.html`:

```html
<!doctype html>
<html><body>
  <ul class="posts">
    <li class="item"><a href="/articles/abc">A relative title</a></li>
    <li class="item"><a href="/articles/def">B relative title</a></li>
  </ul>
</body></html>
```

- [ ] **Step 2: Write failing test**

```python
# tests/adapters/test_html_list.py
from datetime import datetime, UTC
from step2quant.adapters.html_list import HtmlListAdapter


def test_parses_articles_with_dates(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
        date_selector="time.published@datetime",
    )
    items = list(a.parse((fixtures_dir / "html_kirk_report.html").read_bytes()))
    assert len(items) == 2
    assert items[0].title == "Post A"
    assert items[0].url == "https://thekirkreport.com/2026/06/01/post-a/"
    assert items[0].published_at == datetime(2026, 6, 1, 8, 0, tzinfo=UTC)


def test_resolves_relative_urls(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="li.item",
        title_selector="a",
        link_selector="a@href",
    )
    items = list(a.parse((fixtures_dir / "html_relative_urls.html").read_bytes()))
    assert items[0].url == "https://thekirkreport.com/articles/abc"
    assert items[1].url == "https://thekirkreport.com/articles/def"


def test_external_id_falls_back_to_url(fixtures_dir):
    a = HtmlListAdapter(
        url="https://thekirkreport.com/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
    )
    items = list(a.parse((fixtures_dir / "html_kirk_report.html").read_bytes()))
    assert items[0].external_id == items[0].url
```

- [ ] **Step 3: Run test, expect failure**

```bash
uv run pytest tests/adapters/test_html_list.py -v
```
Expected: ModuleNotFoundError.

- [ ] **Step 4: Implement html_list.py**

```python
# src/step2quant/adapters/html_list.py
from __future__ import annotations
from datetime import datetime
from typing import Iterable
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from .base import RawArticle, SourceState


class HtmlListAdapter:
    """
    Generic list-page adapter. Selectors support an optional '@attr' suffix to
    extract an attribute instead of text. Example: 'a@href'.
    """
    name = "html_list"

    def __init__(self, url: str, item_selector: str,
                 title_selector: str, link_selector: str,
                 date_selector: str | None = None, **_):
        self.url = url
        self.item_selector = item_selector
        self.title_selector = title_selector
        self.link_selector = link_selector
        self.date_selector = date_selector

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        soup = BeautifulSoup(body, "lxml")
        out: list[RawArticle] = []
        for el in soup.select(self.item_selector):
            title = self._extract(el, self.title_selector)
            link = self._extract(el, self.link_selector)
            if not (title and link):
                continue
            link = urljoin(self.url, link)
            published = None
            if self.date_selector:
                dt_raw = self._extract(el, self.date_selector)
                if dt_raw:
                    published = self._parse_dt(dt_raw)
            out.append(RawArticle(
                external_id=link,
                url=link,
                title=title.strip(),
                published_at=published,
                raw_meta={},
            ))
        return out

    @staticmethod
    def _extract(el, selector: str) -> str | None:
        sel, _, attr = selector.partition("@")
        target = el.select_one(sel) if sel else el
        if target is None:
            return None
        return target.get(attr) if attr else target.get_text(strip=True)

    @staticmethod
    def _parse_dt(s: str) -> datetime | None:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/adapters/test_html_list.py -v
```
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/adapters/html_list.py tests/fixtures/html_*.html tests/adapters/test_html_list.py
git commit -m "feat(adapters): HtmlList adapter with @attr selector syntax"
```

---

## Task 11: SSRN adapter (JSON API)

**Files:**
- Create: `src/step2quant/adapters/ssrn.py`
- Create: `tests/fixtures/ssrn_finance.json`
- Create: `tests/adapters/test_ssrn.py`

- [ ] **Step 1: Create fixture**

`tests/fixtures/ssrn_finance.json`:

```json
{
  "papers": [
    {
      "abstract_id": 4123456,
      "title": "On the Cross-Section of Returns",
      "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4123456",
      "publication_date": "2026-05-30T00:00:00Z",
      "authors": [{"first_name": "Eugene", "last_name": "Fama"}],
      "abstract": "We study..."
    },
    {
      "abstract_id": 4123457,
      "title": "Liquidity and Asset Prices",
      "url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4123457",
      "publication_date": "2026-05-29T00:00:00Z",
      "authors": [{"first_name": "Yakov", "last_name": "Amihud"}]
    }
  ],
  "total": 2
}
```

- [ ] **Step 2: Write failing test**

```python
# tests/adapters/test_ssrn.py
from datetime import datetime, UTC
from step2quant.adapters.ssrn import SsrnAdapter


def test_ssrn_parses_papers(fixtures_dir):
    body = (fixtures_dir / "ssrn_finance.json").read_bytes()
    items = list(SsrnAdapter(network_id=203).parse(body))
    assert len(items) == 2
    assert items[0].external_id == "ssrn-4123456"
    assert items[0].title == "On the Cross-Section of Returns"
    assert items[0].url == "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4123456"
    assert items[0].published_at == datetime(2026, 5, 30, tzinfo=UTC)
    assert items[0].raw_meta["authors"] == ["Eugene Fama"]
    assert items[0].raw_meta["abstract"].startswith("We study")
```

- [ ] **Step 3: Run test, expect failure**

```bash
uv run pytest tests/adapters/test_ssrn.py -v
```
Expected: ImportError.

- [ ] **Step 4: Implement ssrn.py**

```python
# src/step2quant/adapters/ssrn.py
from __future__ import annotations
import json
from datetime import datetime
from typing import Iterable
from .base import RawArticle, SourceState


class SsrnAdapter:
    name = "ssrn"
    BASE = "https://papers.ssrn.com/sol3/JELJOUR_Results.cfm"

    def __init__(self, network_id: int, max_per_run: int = 30, **_):
        self.network_id = network_id
        self.max_per_run = max_per_run

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")

    def parse(self, body: bytes) -> Iterable[RawArticle]:
        data = json.loads(body)
        out: list[RawArticle] = []
        for p in (data.get("papers") or [])[: self.max_per_run]:
            authors = [f"{a.get('first_name','').strip()} {a.get('last_name','').strip()}".strip()
                       for a in p.get("authors", [])]
            raw_meta: dict = {}
            if authors: raw_meta["authors"] = authors
            if p.get("abstract"): raw_meta["abstract"] = p["abstract"]

            published = None
            if p.get("publication_date"):
                try:
                    published = datetime.fromisoformat(p["publication_date"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            out.append(RawArticle(
                external_id=f"ssrn-{p['abstract_id']}",
                url=p["url"],
                title=p["title"],
                published_at=published,
                raw_meta=raw_meta,
            ))
        return out

    def build_url(self) -> str:
        return f"{self.BASE}?network_id={self.network_id}&format=json"
```

- [ ] **Step 5: Run test, expect pass**

```bash
uv run pytest tests/adapters/test_ssrn.py -v
```
Expected: 1 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/adapters/ssrn.py tests/fixtures/ssrn_finance.json tests/adapters/test_ssrn.py
git commit -m "feat(adapters): SSRN JSON adapter"
```

---

## Task 12: PlaywrightHtml adapter + REGISTRY

**Files:**
- Create: `src/step2quant/adapters/playwright_html.py`
- Modify: `src/step2quant/adapters/__init__.py`
- Create: `tests/adapters/test_registry.py`

- [ ] **Step 1: Write failing test**

```python
# tests/adapters/test_registry.py
from step2quant.adapters import REGISTRY, build_adapter


def test_registry_contains_all_four():
    assert set(REGISTRY.keys()) == {"rss", "html_list", "ssrn", "playwright_html"}


def test_build_html_list_adapter():
    a = build_adapter(
        "html_list",
        url="https://x.com/",
        item_selector="li",
        title_selector="a",
        link_selector="a@href",
    )
    assert a.name == "html_list"
    assert a.url == "https://x.com/"


def test_build_unknown_raises():
    import pytest
    with pytest.raises(KeyError):
        build_adapter("nope")
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/adapters/test_registry.py -v
```
Expected: ImportError on REGISTRY.

- [ ] **Step 3: Implement playwright_html.py**

```python
# src/step2quant/adapters/playwright_html.py
from __future__ import annotations
from typing import Iterable
from .base import RawArticle, SourceState
from .html_list import HtmlListAdapter


class PlaywrightHtmlAdapter(HtmlListAdapter):
    """
    Same selector contract as HtmlListAdapter, but its presence signals to the
    collector to fetch via BrowserFetcher (Playwright) instead of httpx.
    """
    name = "playwright_html"

    def __init__(self, wait_for: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.wait_for = wait_for

    def fetch(self, state: SourceState) -> Iterable[RawArticle]:
        raise NotImplementedError("collector injects HTTP body via parse()")
```

- [ ] **Step 4: Modify adapters/__init__.py**

```python
# src/step2quant/adapters/__init__.py
from .base import RawArticle, SourceState, SourceAdapter, NeedsBrowser, RateLimited
from .rss import RssAdapter
from .html_list import HtmlListAdapter
from .ssrn import SsrnAdapter
from .playwright_html import PlaywrightHtmlAdapter

REGISTRY: dict[str, type] = {
    "rss": RssAdapter,
    "html_list": HtmlListAdapter,
    "ssrn": SsrnAdapter,
    "playwright_html": PlaywrightHtmlAdapter,
}


def build_adapter(name: str, **params):
    if name not in REGISTRY:
        raise KeyError(f"unknown adapter: {name}")
    return REGISTRY[name](**params)


__all__ = [
    "RawArticle", "SourceState", "SourceAdapter", "NeedsBrowser", "RateLimited",
    "RssAdapter", "HtmlListAdapter", "SsrnAdapter", "PlaywrightHtmlAdapter",
    "REGISTRY", "build_adapter",
]
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/adapters/ -v
```
Expected: all adapter tests pass.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/adapters/playwright_html.py src/step2quant/adapters/__init__.py \
        tests/adapters/test_registry.py
git commit -m "feat(adapters): registry + Playwright adapter (selector reuse)"
```

---

## Task 13: FetchClient — UA rotation + jitter + retries + status mapping

**Files:**
- Create: `src/step2quant/fetching/__init__.py`
- Create: `src/step2quant/fetching/client.py`
- Create: `tests/fetching/__init__.py`
- Create: `tests/fetching/test_client.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/fetching/test_client.py
import pytest
import httpx
from step2quant.fetching.client import FetchClient, FetchResult, UA_POOL
from step2quant.adapters.base import SourceState, NeedsBrowser, RateLimited


def make_transport(responses):
    """responses is a list of (status, headers, body) tuples consumed in order."""
    it = iter(responses)
    def handler(request):
        status, headers, body = next(it)
        return httpx.Response(status, headers=headers, content=body)
    return httpx.MockTransport(handler)


def test_get_returns_ok_result_on_200():
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=1,
                         transport=make_transport([(200, {"etag": '"abc"'}, b"hello")]))
    r = client.get("https://x.com/")
    assert r.status == "ok"
    assert r.body == b"hello"
    assert r.etag == '"abc"'


def test_get_returns_not_modified_on_304():
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=1,
                         transport=make_transport([(304, {}, b"")]))
    r = client.get("https://x.com/", state=SourceState(etag='"abc"'))
    assert r.status == "not_modified"


def test_get_raises_needs_browser_on_403_with_cf():
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=1,
                         transport=make_transport([(403, {"server": "cloudflare", "cf-ray": "x"}, b"")]))
    with pytest.raises(NeedsBrowser):
        client.get("https://x.com/")


def test_get_raises_rate_limited_on_429():
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=1,
                         transport=make_transport([(429, {"retry-after": "60"}, b"")]))
    with pytest.raises(RateLimited) as ei:
        client.get("https://x.com/")
    assert ei.value.retry_after == 60.0


def test_ua_pool_has_multiple_real_uas():
    assert len(UA_POOL) >= 5
    assert all("Mozilla" in ua for ua in UA_POOL)


def test_etag_sent_when_state_has_etag():
    captured = {}
    def handler(req):
        captured["if_none_match"] = req.headers.get("if-none-match")
        captured["user_agent"] = req.headers.get("user-agent")
        return httpx.Response(200, content=b"")
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=1,
                         transport=httpx.MockTransport(handler))
    client.get("https://x.com/", state=SourceState(etag='"v1"', last_modified="Mon, 01 Jun 2026 00:00:00 GMT"))
    assert captured["if_none_match"] == '"v1"'
    assert captured["user_agent"] in UA_POOL


def test_retries_on_transport_error_then_succeeds():
    n = {"called": 0}
    def handler(req):
        n["called"] += 1
        if n["called"] < 3:
            raise httpx.ConnectError("boom")
        return httpx.Response(200, content=b"ok")
    client = FetchClient(min_delay=0, max_delay=0, retry_attempts=3,
                         transport=httpx.MockTransport(handler))
    r = client.get("https://x.com/")
    assert r.status == "ok"
    assert n["called"] == 3
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/fetching/test_client.py -v
```
Expected: ModuleNotFoundError.

- [ ] **Step 3: Implement fetching package**

```python
# src/step2quant/fetching/__init__.py
```

```python
# src/step2quant/fetching/client.py
from __future__ import annotations
import random
import time
from dataclasses import dataclass
from typing import Literal
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

from step2quant.adapters.base import SourceState, NeedsBrowser, RateLimited


UA_POOL = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:127.0) Gecko/20100101 Firefox/127.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
]


@dataclass
class FetchResult:
    status: Literal["ok", "not_modified"]
    body: bytes = b""
    etag: str | None = None
    last_modified: str | None = None


def _is_cloudflare_block(resp: httpx.Response) -> bool:
    server = resp.headers.get("server", "").lower()
    if "cloudflare" in server: return True
    if resp.headers.get("cf-ray"): return True
    if resp.status_code in (403, 503) and b"Just a moment" in resp.content[:2048]:
        return True
    return False


class FetchClient:
    def __init__(self, *, min_delay: float = 3.0, max_delay: float = 15.0,
                 timeout: float = 30.0, retry_attempts: int = 3,
                 transport: httpx.BaseTransport | None = None):
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.retry_attempts = retry_attempts
        self._client = httpx.Client(
            timeout=timeout, follow_redirects=True, http2=True,
            transport=transport,
        )

    def get(self, url: str, state: SourceState | None = None) -> FetchResult:
        retryer = retry(
            stop=stop_after_attempt(self.retry_attempts),
            wait=wait_exponential_jitter(initial=2, max=30),
            retry=retry_if_exception_type((httpx.TransportError,)),
            reraise=True,
        )
        return retryer(self._get_once)(url, state)

    def _get_once(self, url: str, state: SourceState | None) -> FetchResult:
        if self.min_delay > 0 or self.max_delay > 0:
            time.sleep(random.uniform(self.min_delay, self.max_delay))
        headers = {
            "User-Agent": random.choice(UA_POOL),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-Mode": "navigate",
        }
        if state and state.etag:
            headers["If-None-Match"] = state.etag
        if state and state.last_modified:
            headers["If-Modified-Since"] = state.last_modified

        resp = self._client.get(url, headers=headers)
        if resp.status_code == 304:
            return FetchResult(status="not_modified")
        if resp.status_code == 429:
            ra = resp.headers.get("retry-after")
            raise RateLimited(float(ra) if ra else None)
        if resp.status_code in (403, 503) and _is_cloudflare_block(resp):
            raise NeedsBrowser()
        resp.raise_for_status()
        return FetchResult(
            status="ok",
            body=resp.content,
            etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"),
        )

    def close(self) -> None:
        self._client.close()
```

- [ ] **Step 4: Init tests/fetching**

```python
# tests/fetching/__init__.py
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/fetching/ -v
```
Expected: 7 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/fetching/ tests/fetching/
git commit -m "feat(fetching): FetchClient with UA rotation, ETag, retry, Cloudflare detection"
```

---

## Task 14: BrowserFetcher (Playwright singleton)

**Files:**
- Create: `src/step2quant/fetching/browser.py`
- Create: `tests/fetching/test_browser.py`

- [ ] **Step 1: Write smoke test (skipped by default on CI)**

```python
# tests/fetching/test_browser.py
import pytest

@pytest.mark.e2e
def test_browser_fetcher_loads_example():
    from step2quant.fetching.browser import BrowserFetcher
    bf = BrowserFetcher()
    try:
        html = bf.get("https://example.com/")
        assert "Example Domain" in html
    finally:
        bf.close()


def test_browser_fetcher_lazy_init():
    """Construction must not start chromium — important so plain unit runs are fast."""
    from step2quant.fetching.browser import BrowserFetcher
    bf = BrowserFetcher()
    assert bf._browser is None
    bf.close()  # close on uninitialized must be a no-op
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/fetching/test_browser.py -v
```
Expected: import errors.

- [ ] **Step 3: Implement browser.py**

```python
# src/step2quant/fetching/browser.py
from __future__ import annotations
import random
from playwright.sync_api import sync_playwright, Browser, Playwright

from .client import UA_POOL


class BrowserFetcher:
    """Lazy Playwright singleton. Construction is cheap; chromium starts on first get()."""

    def __init__(self) -> None:
        self._p: Playwright | None = None
        self._browser: Browser | None = None

    def _ensure_started(self) -> None:
        if self._browser is not None:
            return
        self._p = sync_playwright().start()
        self._browser = self._p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )

    def get(self, url: str, wait_for: str | None = None, timeout_ms: int = 45000) -> str:
        self._ensure_started()
        assert self._browser is not None
        ctx = self._browser.new_context(
            user_agent=random.choice(UA_POOL),
            locale="en-US",
            timezone_id="America/New_York",
            viewport={"width": 1440, "height": 900},
        )
        try:
            page = ctx.new_page()
            try:
                # Minimal anti-detection script — hide webdriver flag
                page.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                )
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                if wait_for:
                    page.wait_for_selector(wait_for, timeout=15000)
                return page.content()
            finally:
                page.close()
        finally:
            ctx.close()

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._p is not None:
            self._p.stop()
            self._p = None
```

- [ ] **Step 4: Run unit test (e2e skipped)**

```bash
uv run pytest tests/fetching/test_browser.py -v -m "not e2e"
```
Expected: 1 passed, 1 deselected.

- [ ] **Step 5: Smoke-test browser (one-off, optional)**

```bash
uv run pytest tests/fetching/test_browser.py -v -m e2e
```
Expected: 1 passed (chromium loads example.com).

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/fetching/browser.py tests/fetching/test_browser.py
git commit -m "feat(fetching): lazy Playwright BrowserFetcher with stealth init script"
```

---

## Task 15: Seed sources.yaml + source loader

**Files:**
- Create: `config/sources.yaml`
- Create: `src/step2quant/core/source_loader.py`
- Create: `tests/test_source_loader.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_source_loader.py
from step2quant.core.source_loader import load_sources_from_yaml


def test_load_sources_yaml(tmp_path):
    f = tmp_path / "sources.yaml"
    f.write_text("""
- slug: seeking_alpha
  name: Seeking Alpha
  adapter: rss
  url: https://seekingalpha.com/feed.xml
  enabled: true

- slug: kirk
  name: Kirk
  adapter: html_list
  url: https://thekirkreport.com/
  params:
    item_selector: article.post
    title_selector: h2 a
    link_selector: h2 a@href
  enabled: false
""")
    defs = load_sources_from_yaml(f)
    assert len(defs) == 2
    assert defs[0].slug == "seeking_alpha"
    assert defs[0].adapter == "rss"
    assert defs[0].url == "https://seekingalpha.com/feed.xml"
    assert defs[0].enabled is True
    assert defs[1].params["item_selector"] == "article.post"
    assert defs[1].enabled is False
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/test_source_loader.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement loader**

```python
# src/step2quant/core/source_loader.py
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import yaml


@dataclass
class SourceDef:
    slug: str
    name: str
    adapter: str
    url: str | None = None
    enabled: bool = True
    params: dict = field(default_factory=dict)


def load_sources_from_yaml(path: Path) -> list[SourceDef]:
    raw = yaml.safe_load(path.read_text())
    out = []
    for entry in raw:
        out.append(SourceDef(
            slug=entry["slug"],
            name=entry["name"],
            adapter=entry["adapter"],
            url=entry.get("url"),
            enabled=entry.get("enabled", True),
            params=entry.get("params") or {},
        ))
    return out
```

- [ ] **Step 4: Create config/sources.yaml with seed sources from Table 2-1**

```yaml
# config/sources.yaml — seed list from "交易理念的来源" (Table 2-1)

- slug: ssrn_fin_planning
  name: SSRN Financial Planning Network
  adapter: ssrn
  params: { network_id: 203, max_per_run: 30 }
  enabled: true

- slug: nber_working_papers
  name: NBER Working Papers
  adapter: rss
  url: https://www.nber.org/papers.rss
  enabled: true

- slug: yahoo_finance_top
  name: Yahoo Finance Top Stories
  adapter: rss
  url: https://finance.yahoo.com/news/rssindex
  enabled: true

- slug: seeking_alpha_editors_picks
  name: Seeking Alpha Editors' Picks
  adapter: rss
  url: https://seekingalpha.com/feed.xml
  enabled: true

- slug: thestreet_markets
  name: TheStreet Markets
  adapter: rss
  url: https://www.thestreet.com/.rss/full/
  enabled: true

- slug: kirk_report
  name: 科克报告
  adapter: html_list
  url: https://www.thekirkreport.com/
  params:
    item_selector: "article"
    title_selector: "h2.entry-title a"
    link_selector: "h2.entry-title a@href"
    date_selector: "time@datetime"
  enabled: true

- slug: aleablog
  name: 阿列亚的博客
  adapter: rss
  url: https://aleablog.com/feed/
  enabled: true

- slug: abnormal_returns
  name: Abnormal Returns
  adapter: rss
  url: https://abnormalreturns.com/feed/
  enabled: true

- slug: brett_steenbarger
  name: Brett Steenbarger 交易心理学
  adapter: rss
  url: https://traderfeed.blogspot.com/feeds/posts/default
  enabled: true

- slug: epcha_blog
  name: epcha blogspot
  adapter: rss
  url: https://epchan.blogspot.com/feeds/posts/default
  enabled: true

- slug: nytimes_business
  name: NYTimes Business (Mark Hulbert column area)
  adapter: rss
  url: https://rss.nytimes.com/services/xml/rss/nyt/Business.xml
  enabled: true

- slug: economist_finance
  name: Economist Finance & Economics (Buttonwood column area)
  adapter: rss
  url: https://www.economist.com/finance-and-economics/rss.xml
  enabled: true

- slug: tradingmarkets
  name: TradingMarkets
  adapter: html_list
  url: https://www.tradingmarkets.com/
  params:
    item_selector: "article"
    title_selector: "h2 a"
    link_selector: "h2 a@href"
    date_selector: "time@datetime"
  enabled: false        # validate selectors before enabling

- slug: elite_trader_forum
  name: Elite Trader 论坛
  adapter: playwright_html
  url: https://www.elitetrader.com/et/forums/
  params:
    item_selector: ".structItem--thread"
    title_selector: "a.thread-title--gtm"
    link_selector: "a.thread-title--gtm@href"
    wait_for: ".structItem--thread"
  enabled: false        # validate before enabling

- slug: wealth_lab
  name: 财富实验室
  adapter: html_list
  url: https://www.wealth-lab.com/
  params:
    item_selector: "article"
    title_selector: "h2 a"
    link_selector: "h2 a@href"
  enabled: false        # validate before enabling

- slug: sfo_mag
  name: 股票、期货和期权杂志 (SFO Mag)
  adapter: html_list
  url: https://www.sfomag.com/
  params:
    item_selector: "article"
    title_selector: "h2 a"
    link_selector: "h2 a@href"
  enabled: false        # validate before enabling
```

- [ ] **Step 5: Run test, expect pass**

```bash
uv run pytest tests/test_source_loader.py -v
```
Expected: 1 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/core/source_loader.py config/sources.yaml tests/test_source_loader.py
git commit -m "feat(core): source yaml loader + seed 18 sources from Table 2-1"
```

---

## Task 16: Collector — sync sources.yaml → DB

**Files:**
- Create: `src/step2quant/pipeline/__init__.py`
- Create: `src/step2quant/pipeline/collector.py`
- Create: `tests/pipeline/__init__.py`
- Create: `tests/pipeline/test_collector_sync.py`

- [ ] **Step 1: Write failing test**

```python
# tests/pipeline/test_collector_sync.py
from pathlib import Path
from step2quant.core.models import Base, Source
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.pipeline.collector import sync_sources_from_yaml


def test_sync_creates_new_sources(postgresql, tmp_path):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)

    f = tmp_path / "s.yaml"
    f.write_text("""
- slug: a
  name: A
  adapter: rss
  url: http://a/
  enabled: true
- slug: b
  name: B
  adapter: ssrn
  enabled: false
""")
    sync_sources_from_yaml(engine, f)
    with session_scope(engine) as s:
        assert s.query(Source).count() == 2
        assert s.query(Source).filter_by(slug="b").one().enabled is False


def test_sync_updates_existing(postgresql, tmp_path):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    f = tmp_path / "s.yaml"
    f.write_text("- {slug: a, name: A1, adapter: rss, url: http://a/, enabled: true}\n")
    sync_sources_from_yaml(engine, f)
    f.write_text("- {slug: a, name: A2, adapter: rss, url: http://a-new/, enabled: false}\n")
    sync_sources_from_yaml(engine, f)
    with session_scope(engine) as s:
        a = s.query(Source).filter_by(slug="a").one()
        assert a.name == "A2"
        assert a.enabled is False
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/pipeline/test_collector_sync.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement pipeline package + sync function**

```python
# src/step2quant/pipeline/__init__.py
```

```python
# src/step2quant/pipeline/collector.py
from __future__ import annotations
from pathlib import Path
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.core.db import session_scope
from step2quant.core.models import Source
from step2quant.core.source_loader import load_sources_from_yaml, SourceDef


def sync_sources_from_yaml(engine: Engine, yaml_path: Path) -> None:
    """Upsert sources defined in YAML into the DB. Does not delete sources removed from YAML
    (they can be disabled instead)."""
    defs = load_sources_from_yaml(yaml_path)
    with session_scope(engine) as s:
        for d in defs:
            existing = s.query(Source).filter_by(slug=d.slug).one_or_none()
            if existing is None:
                s.add(Source(
                    slug=d.slug, name=d.name, adapter=d.adapter,
                    enabled=d.enabled,
                ))
            else:
                existing.name = d.name
                existing.adapter = d.adapter
                existing.enabled = d.enabled
```

- [ ] **Step 4: Init tests/pipeline**

```python
# tests/pipeline/__init__.py
```

- [ ] **Step 5: Run tests, expect pass**

```bash
uv run pytest tests/pipeline/test_collector_sync.py -v
```
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/pipeline/__init__.py src/step2quant/pipeline/collector.py \
        tests/pipeline/__init__.py tests/pipeline/test_collector_sync.py
git commit -m "feat(pipeline): sync sources.yaml to DB (upsert by slug)"
```

---

## Task 17: Collector — single-source fetch loop with dedup

**Files:**
- Modify: `src/step2quant/pipeline/collector.py`
- Create: `tests/pipeline/test_collector_fetch.py`

- [ ] **Step 1: Write failing test**

```python
# tests/pipeline/test_collector_fetch.py
from datetime import datetime, UTC
from step2quant.core.models import Base, Source, Article
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.pipeline.collector import collect_one_source
from step2quant.adapters.base import RawArticle, SourceState


class FakeAdapter:
    name = "fake"
    def __init__(self, items): self._items = items
    def fetch(self, state: SourceState):
        return iter(self._items)


def _setup(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="fake", enabled=True)
        s.add(src); s.flush()
        src_id = src.id
    return engine, src_id


def test_collect_inserts_articles(postgresql):
    engine, src_id = _setup(postgresql)
    adapter = FakeAdapter([
        RawArticle(external_id="a", url="http://x/a", title="A",
                   published_at=datetime.now(UTC), raw_meta={}),
        RawArticle(external_id="b", url="http://x/b", title="B",
                   published_at=datetime.now(UTC), raw_meta={"k": "v"}),
    ])
    collect_one_source(engine, src_id, adapter)
    with session_scope(engine) as s:
        rows = s.query(Article).order_by(Article.title).all()
        assert [r.title for r in rows] == ["A", "B"]
        assert rows[1].raw_meta == {"k": "v"}


def test_collect_dedupes_repeated_runs(postgresql):
    engine, src_id = _setup(postgresql)
    item = RawArticle(external_id="a", url="http://x/a", title="A")
    collect_one_source(engine, src_id, FakeAdapter([item]))
    collect_one_source(engine, src_id, FakeAdapter([item, item]))   # same ext_id twice
    with session_scope(engine) as s:
        assert s.query(Article).count() == 1


def test_collect_updates_last_success_at(postgresql):
    engine, src_id = _setup(postgresql)
    collect_one_source(engine, src_id, FakeAdapter([
        RawArticle(external_id="a", url="http://x/a", title="A")
    ]))
    with session_scope(engine) as s:
        src = s.get(Source, src_id)
        assert src.last_run_at is not None
        assert src.last_success_at is not None
        assert src.consecutive_failures == 0
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/pipeline/test_collector_fetch.py -v
```
Expected: ImportError on `collect_one_source`.

- [ ] **Step 3: Extend collector.py**

Append to `src/step2quant/pipeline/collector.py`:

```python
import uuid
from datetime import datetime, UTC
from typing import Iterable
import structlog
from sqlalchemy.exc import IntegrityError

from step2quant.adapters.base import RawArticle, SourceState, SourceAdapter
from step2quant.core.models import Article

log = structlog.get_logger()


def collect_one_source(engine: Engine, source_id: uuid.UUID, adapter: SourceAdapter,
                       state: SourceState | None = None) -> int:
    """Fetch articles from `adapter`, insert dedupe'd into DB, update source status.
    Returns count of new articles inserted. Caller catches exceptions for failure tracking."""
    state = state or SourceState()
    new_count = 0
    try:
        items: Iterable[RawArticle] = adapter.fetch(state)
        with session_scope(engine) as s:
            for item in items:
                article = Article(
                    source_id=source_id,
                    external_id=item.external_id,
                    url=item.url,
                    title=item.title,
                    published_at=item.published_at,
                    raw_meta=item.raw_meta,
                )
                s.add(article)
                try:
                    s.flush()
                    new_count += 1
                except IntegrityError:
                    s.rollback()                  # duplicate (source_id, external_id)
            src = s.get(Source, source_id)
            src.last_run_at = datetime.now(UTC)
            src.last_success_at = datetime.now(UTC)
            src.consecutive_failures = 0
            src.last_error = None
        log.info("source.fetched", source_id=str(source_id), new=new_count)
        return new_count
    except Exception:
        raise
```

(`Engine` and `session_scope` already imported at top of file.)

- [ ] **Step 4: Run tests, expect pass**

```bash
uv run pytest tests/pipeline/test_collector_fetch.py -v
```
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/pipeline/collector.py tests/pipeline/test_collector_fetch.py
git commit -m "feat(collector): single-source fetch loop with UNIQUE-based dedup"
```

---

## Task 18: Collector — failure handling, auto-disable, isolation across sources

**Files:**
- Modify: `src/step2quant/pipeline/collector.py`
- Create: `tests/pipeline/test_collector_failures.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/pipeline/test_collector_failures.py
from datetime import datetime, UTC
from step2quant.core.models import Base, Source, Article
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.pipeline.collector import collect_one_source_safe, AUTO_DISABLE_THRESHOLD
from step2quant.adapters.base import RawArticle


class GoodAdapter:
    name = "ok"
    def fetch(self, state): return [RawArticle("a", "http://x/a", "A")]


class BadAdapter:
    name = "boom"
    def fetch(self, state): raise RuntimeError("kaboom")


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine


def test_failed_source_increments_counter(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="boom"); s.add(src); s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, BadAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == 1
        assert "kaboom" in (src.last_error or "")


def test_auto_disable_after_threshold(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="boom",
                     consecutive_failures=AUTO_DISABLE_THRESHOLD - 1)
        s.add(src); s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, BadAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == AUTO_DISABLE_THRESHOLD
        assert src.enabled is False


def test_success_resets_counter(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="x", name="X", adapter="ok", consecutive_failures=5,
                     last_error="prev")
        s.add(src); s.flush()
        sid = src.id
    collect_one_source_safe(engine, sid, GoodAdapter())
    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.consecutive_failures == 0
        assert src.last_error is None
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/pipeline/test_collector_failures.py -v
```
Expected: ImportError on `collect_one_source_safe`.

- [ ] **Step 3: Append to collector.py**

```python
AUTO_DISABLE_THRESHOLD = 7


def collect_one_source_safe(engine: Engine, source_id: uuid.UUID,
                            adapter: SourceAdapter,
                            state: SourceState | None = None) -> int:
    """Wrap collect_one_source with structured failure tracking. Never raises."""
    try:
        return collect_one_source(engine, source_id, adapter, state)
    except Exception as exc:
        with session_scope(engine) as s:
            src = s.get(Source, source_id)
            if src is not None:
                src.consecutive_failures = (src.consecutive_failures or 0) + 1
                src.last_run_at = datetime.now(UTC)
                src.last_error = f"{type(exc).__name__}: {exc}"[:1000]
                if src.consecutive_failures >= AUTO_DISABLE_THRESHOLD:
                    src.enabled = False
                    log.warning("source.auto_disabled", source_id=str(source_id),
                                consecutive_failures=src.consecutive_failures)
        log.warning("source.failed", source_id=str(source_id),
                    error=f"{type(exc).__name__}: {exc}")
        return 0
```

- [ ] **Step 4: Run tests, expect pass**

```bash
uv run pytest tests/pipeline/test_collector_failures.py -v
```
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/pipeline/collector.py tests/pipeline/test_collector_failures.py
git commit -m "feat(collector): failure tracking with auto-disable at 7 consecutive failures"
```

---

## Task 19: Collector — wire HTTP fetching to adapters (RSS / HtmlList / SSRN / Playwright)

**Files:**
- Modify: `src/step2quant/pipeline/collector.py`
- Create: `tests/pipeline/test_collector_dispatch.py`

- [ ] **Step 1: Write failing test**

```python
# tests/pipeline/test_collector_dispatch.py
from unittest.mock import MagicMock
from step2quant.pipeline.collector import dispatch_fetch_for_source
from step2quant.adapters.rss import RssAdapter
from step2quant.adapters.html_list import HtmlListAdapter
from step2quant.adapters.playwright_html import PlaywrightHtmlAdapter
from step2quant.adapters.ssrn import SsrnAdapter
from step2quant.adapters.base import SourceState
from step2quant.fetching.client import FetchResult


def test_dispatch_uses_http_for_html_list():
    http = MagicMock()
    http.get.return_value = FetchResult(status="ok",
        body=b'<html><body><article class="post"><h2 class="entry-title"><a href="https://x/a">T</a></h2></article></body></html>')
    browser = MagicMock()
    adapter = HtmlListAdapter(
        url="https://x/",
        item_selector="article.post",
        title_selector="h2.entry-title a",
        link_selector="h2.entry-title a@href",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=False))
    assert items[0].title == "T"
    http.get.assert_called_once()
    browser.get.assert_not_called()


def test_dispatch_uses_browser_for_playwright_adapter():
    http = MagicMock()
    browser = MagicMock()
    browser.get.return_value = '<html><body><li class="t"><a href="https://x/a">P</a></li></body></html>'
    adapter = PlaywrightHtmlAdapter(
        url="https://x/", item_selector="li.t",
        title_selector="a", link_selector="a@href", wait_for="li.t",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=False))
    assert items[0].title == "P"
    browser.get.assert_called_once_with("https://x/", wait_for="li.t")


def test_dispatch_uses_browser_when_prefers_browser_true():
    http = MagicMock()
    browser = MagicMock()
    browser.get.return_value = '<html><body><article class="post"><h2 class="entry-title"><a href="https://x/a">T</a></h2></article></body></html>'
    adapter = HtmlListAdapter(
        url="https://x/", item_selector="article.post",
        title_selector="h2.entry-title a", link_selector="h2.entry-title a@href",
    )
    items = list(dispatch_fetch_for_source(http, browser, adapter, SourceState(),
                                            prefers_browser=True))
    assert items[0].title == "T"
    browser.get.assert_called_once()
    http.get.assert_not_called()


def test_dispatch_not_modified_yields_empty(monkeypatch):
    http = MagicMock()
    http.get.return_value = FetchResult(status="not_modified")
    adapter = HtmlListAdapter(
        url="https://x/", item_selector="article.post",
        title_selector="a", link_selector="a@href",
    )
    items = list(dispatch_fetch_for_source(http, MagicMock(), adapter,
                                            SourceState(etag='"v1"'),
                                            prefers_browser=False))
    assert items == []
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/pipeline/test_collector_dispatch.py -v
```
Expected: ImportError on `dispatch_fetch_for_source`.

- [ ] **Step 3: Append to collector.py**

```python
from step2quant.adapters import (
    RssAdapter, HtmlListAdapter, SsrnAdapter, PlaywrightHtmlAdapter,
    NeedsBrowser,
)
from step2quant.fetching.client import FetchClient, FetchResult
from step2quant.fetching.browser import BrowserFetcher


def dispatch_fetch_for_source(
    http: FetchClient,
    browser: BrowserFetcher,
    adapter,
    state: SourceState,
    *, prefers_browser: bool,
) -> Iterable[RawArticle]:
    """Choose fetcher based on adapter type and prefers_browser flag,
    then hand body to adapter.parse(). RSS uses feedparser directly via httpx body.
    """
    if isinstance(adapter, PlaywrightHtmlAdapter) or prefers_browser:
        html = browser.get(adapter.url, wait_for=getattr(adapter, "wait_for", None))
        return adapter.parse(html.encode("utf-8"))

    if isinstance(adapter, SsrnAdapter):
        url = adapter.build_url()
    elif isinstance(adapter, (RssAdapter, HtmlListAdapter)):
        url = adapter.url
    else:
        raise TypeError(f"unsupported adapter type: {type(adapter).__name__}")

    result: FetchResult = http.get(url, state=state)
    if result.status == "not_modified":
        return iter([])
    # Persist conditional-fetch metadata back to state for the caller
    state.etag = result.etag or state.etag
    state.last_modified = result.last_modified or state.last_modified
    return adapter.parse(result.body)
```

- [ ] **Step 4: Run tests, expect pass**

```bash
uv run pytest tests/pipeline/test_collector_dispatch.py -v
```
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/pipeline/collector.py tests/pipeline/test_collector_dispatch.py
git commit -m "feat(collector): dispatch_fetch_for_source routing http vs browser"
```

---

## Task 20: Collector — top-level run loop with NeedsBrowser auto-upgrade

**Files:**
- Modify: `src/step2quant/pipeline/collector.py`
- Create: `tests/pipeline/test_collector_run.py`

- [ ] **Step 1: Write failing test**

```python
# tests/pipeline/test_collector_run.py
from unittest.mock import MagicMock, patch
from step2quant.core.models import Base, Source, Article
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.pipeline.collector import run_collector
from step2quant.adapters.base import RawArticle, NeedsBrowser


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine, url


def test_run_skips_disabled_sources(postgresql):
    engine, _ = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="on", name="On", adapter="rss", enabled=True))
        s.add(Source(slug="off", name="Off", adapter="rss", enabled=False))

    visited = []
    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        visited.append("called")
        return []

    with patch("step2quant.pipeline.collector.dispatch_fetch_for_source",
               side_effect=fake_dispatch), \
         patch("step2quant.pipeline.collector.FetchClient"), \
         patch("step2quant.pipeline.collector.BrowserFetcher"), \
         patch("step2quant.pipeline.collector.build_adapter") as ba:
        ba.return_value = MagicMock(url="http://x/")
        run_collector(engine, sources_yaml=None)

    assert len(visited) == 1   # only the enabled one


def test_run_auto_upgrades_on_needs_browser(postgresql):
    engine, _ = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="cf", name="CF", adapter="html_list", enabled=True)
        s.add(src); s.flush()
        sid = src.id

    call_count = {"n": 0}
    def fake_dispatch(http, browser, adapter, state, *, prefers_browser):
        call_count["n"] += 1
        if call_count["n"] == 1 and not prefers_browser:
            raise NeedsBrowser()
        return [RawArticle(external_id="a", url="u", title="t")]

    with patch("step2quant.pipeline.collector.dispatch_fetch_for_source", side_effect=fake_dispatch), \
         patch("step2quant.pipeline.collector.FetchClient"), \
         patch("step2quant.pipeline.collector.BrowserFetcher"), \
         patch("step2quant.pipeline.collector.build_adapter") as ba:
        ba.return_value = MagicMock(url="https://cf/")
        run_collector(engine, sources_yaml=None)

    with session_scope(engine) as s:
        src = s.get(Source, sid)
        assert src.prefers_browser is True
        assert s.query(Article).count() == 1
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/pipeline/test_collector_run.py -v
```
Expected: ImportError on `run_collector`.

- [ ] **Step 3: Append to collector.py**

```python
import sys
import click
from step2quant.adapters import build_adapter
from step2quant.core.source_loader import load_sources_from_yaml
from step2quant.core.config import load_settings


def run_collector(engine: Engine, sources_yaml: Path | None = None) -> None:
    """Top-level entry: iterate all enabled sources, dispatch, persist."""
    if sources_yaml is not None:
        sync_sources_from_yaml(engine, sources_yaml)

    settings = _safe_settings()
    http = FetchClient(
        min_delay=settings.fetch.min_delay,
        max_delay=settings.fetch.max_delay,
        timeout=settings.fetch.request_timeout,
        retry_attempts=settings.fetch.retry_attempts,
    )
    browser = BrowserFetcher()
    try:
        with session_scope(engine) as s:
            enabled = (
                s.query(Source)
                 .filter(Source.enabled.is_(True))
                 .order_by(Source.slug)
                 .all()
            )
            sources_to_run = [
                (src.id, src.slug, src.adapter, src.prefers_browser,
                 SourceState(etag=src.etag, last_modified=src.last_modified,
                             last_run_at=src.last_run_at))
                for src in enabled
            ]
            # Pre-load adapter params from YAML if available
            param_map = _load_params_from_yaml() if sources_yaml or _has_yaml() else {}

        for sid, slug, adapter_name, prefers_browser, state in sources_to_run:
            params = param_map.get(slug, {})
            adapter = build_adapter(adapter_name, **params)
            _collect_with_browser_upgrade(engine, sid, http, browser, adapter,
                                          state, prefers_browser)
    finally:
        http.close()
        browser.close()


def _collect_with_browser_upgrade(engine, source_id, http, browser, adapter, state,
                                  prefers_browser):
    try:
        items = list(dispatch_fetch_for_source(http, browser, adapter, state,
                                               prefers_browser=prefers_browser))
        _persist(engine, source_id, items, state)
    except NeedsBrowser:
        log.info("source.upgrading_to_browser", source_id=str(source_id))
        with session_scope(engine) as s:
            src = s.get(Source, source_id)
            src.prefers_browser = True
        items = list(dispatch_fetch_for_source(http, browser, adapter, state,
                                               prefers_browser=True))
        _persist(engine, source_id, items, state)
    except Exception as exc:
        with session_scope(engine) as s:
            src = s.get(Source, source_id)
            src.consecutive_failures = (src.consecutive_failures or 0) + 1
            src.last_run_at = datetime.now(UTC)
            src.last_error = f"{type(exc).__name__}: {exc}"[:1000]
            if src.consecutive_failures >= AUTO_DISABLE_THRESHOLD:
                src.enabled = False
        log.warning("source.failed", source_id=str(source_id), error=str(exc))


def _persist(engine, source_id, items, state):
    new_count = 0
    with session_scope(engine) as s:
        for item in items:
            article = Article(
                source_id=source_id,
                external_id=item.external_id, url=item.url, title=item.title,
                published_at=item.published_at, raw_meta=item.raw_meta,
            )
            s.add(article)
            try:
                s.flush()
                new_count += 1
            except IntegrityError:
                s.rollback()
        src = s.get(Source, source_id)
        src.last_run_at = datetime.now(UTC)
        src.last_success_at = datetime.now(UTC)
        src.consecutive_failures = 0
        src.last_error = None
        if state.etag:          src.etag = state.etag
        if state.last_modified: src.last_modified = state.last_modified
    log.info("source.persisted", source_id=str(source_id), new=new_count)


def _safe_settings():
    try:
        return load_settings()
    except Exception:
        from step2quant.core.config import FetchSettings, CollectorSettings, NotifierSettings, Settings
        return Settings(fetch=FetchSettings(min_delay=0, max_delay=0))


def _has_yaml() -> bool:
    return Path("config/sources.yaml").exists()


def _load_params_from_yaml() -> dict:
    if not _has_yaml(): return {}
    out = {}
    for d in load_sources_from_yaml(Path("config/sources.yaml")):
        params = dict(d.params or {})
        if d.url and "url" not in params:
            params["url"] = d.url
        out[d.slug] = params
    return out


@click.command()
@click.option("--sources", type=click.Path(exists=True, path_type=Path),
              default=Path("config/sources.yaml"))
@click.option("--db-url", envvar="STEP2QUANT_DB_URL",
              default="postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant")
def main(sources: Path, db_url: str) -> None:
    from step2quant.core.logging import configure_logging
    configure_logging()
    from step2quant.core.db import create_engine_from_url
    engine = create_engine_from_url(db_url)
    run_collector(engine, sources_yaml=sources)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run all collector tests, expect pass**

```bash
uv run pytest tests/pipeline/ -v
```
Expected: all green. (Note: `test_run_skips_disabled_sources` uses heavy mocking; if a test glitch appears, simplify the mock plumbing in step 1 rather than weakening the code.)

- [ ] **Step 5: Smoke-run against real DB**

```bash
uv run python -m step2quant.pipeline.collector --sources config/sources.yaml
```
Expected: structured JSON log lines, no traceback. Verify:

```bash
psql postgresql://step2quant:step2quant_dev@localhost:5432/step2quant \
  -c "SELECT slug, last_run_at, consecutive_failures FROM sources ORDER BY slug;"
```
Expected: all sources have a non-null `last_run_at`.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/pipeline/collector.py tests/pipeline/test_collector_run.py
git commit -m "feat(collector): top-level run loop with NeedsBrowser auto-upgrade"
```

---

## Task 21: Renderer — Jinja2 templates (HTML + text)

**Files:**
- Create: `src/step2quant/notification/__init__.py`
- Create: `src/step2quant/notification/templates/digest.html.j2`
- Create: `src/step2quant/notification/templates/digest.txt.j2`
- Create: `src/step2quant/notification/renderer.py`
- Create: `tests/notification/__init__.py`
- Create: `tests/notification/test_renderer.py`

- [ ] **Step 1: Create templates**

`src/step2quant/notification/templates/digest.html.j2`:

```jinja
<!doctype html>
<html><head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1a1a1a;background:#fafafa;margin:0;padding:24px;">
<table width="640" cellpadding="0" cellspacing="0" border="0" align="center" style="background:#fff;border:1px solid #e5e5e5;border-radius:8px;">
  <tr><td style="padding:24px;">
    <h1 style="font-size:20px;margin:0 0 4px;">step2Quant Daily — {{ run_date }}</h1>
    <p style="color:#666;font-size:13px;margin:0 0 24px;">
      {{ total }} new · {{ source_count }} sources{% if failures %} · {{ failures|length }} failed{% endif %}
    </p>

    {% for group in groups %}
      <h2 style="font-size:15px;border-bottom:1px solid #ddd;padding:8px 0;margin:0 0 4px;">
        {{ group.source.name }}
        <span style="color:#999;font-weight:normal;font-size:12px;">({{ group.items|length }})</span>
      </h2>
      <ul style="padding:0;list-style:none;margin:0 0 16px;">
        {% for a in group.items %}
        <li style="padding:6px 0;border-bottom:1px solid #f0f0f0;">
          <a href="{{ a.url }}" style="color:#0a66c2;text-decoration:none;font-size:14px;">{{ a.title }}</a>
          {% if a.published_at %}
          <span style="color:#999;font-size:12px;display:block;margin-top:2px;">
            {{ a.published_at.strftime("%Y-%m-%d %H:%M UTC") }}
          </span>
          {% endif %}
        </li>
        {% endfor %}
      </ul>
    {% endfor %}

    {% if failures %}
    <div style="background:#fff8e1;border-left:3px solid #f59e0b;padding:8px 12px;margin-top:16px;font-size:12px;color:#92400e;">
      <strong>Source failures:</strong>
      {% for f in failures %}{{ f.source }} ({{ f.error_short }}){% if not loop.last %}; {% endif %}{% endfor %}
    </div>
    {% endif %}
  </td></tr>
</table>
</body></html>
```

`src/step2quant/notification/templates/digest.txt.j2`:

```
step2Quant Daily — {{ run_date }}
{{ total }} new · {{ source_count }} sources{% if failures %} · {{ failures|length }} failed{% endif %}

{% for group in groups %}## {{ group.source.name }} ({{ group.items|length }})
{% for a in group.items %}  - {{ a.title }}
    {{ a.url }}{% if a.published_at %}
    {{ a.published_at.strftime("%Y-%m-%d %H:%M UTC") }}{% endif %}
{% endfor %}
{% endfor %}{% if failures %}
Source failures:
{% for f in failures %}  - {{ f.source }}: {{ f.error_short }}
{% endfor %}{% endif %}
```

- [ ] **Step 2: Write failing test**

```python
# tests/notification/test_renderer.py
from datetime import datetime, UTC
from types import SimpleNamespace
from step2quant.notification.renderer import render_digest, DigestPayload, DigestGroup, DigestFailure


def _article(title, url, dt=None):
    return SimpleNamespace(title=title, url=url, published_at=dt)


def test_renders_html_and_text():
    payload = DigestPayload(
        run_date="2026-06-01",
        groups=[
            DigestGroup(source=SimpleNamespace(name="SSRN"),
                        items=[_article("Paper A", "https://ssrn/a",
                                        datetime(2026, 6, 1, 10, 0, tzinfo=UTC))]),
            DigestGroup(source=SimpleNamespace(name="Seeking Alpha"),
                        items=[_article("Why TSLA", "https://sa/x")]),
        ],
        failures=[DigestFailure(source="kirk", error_short="Timeout")],
    )
    html, text = render_digest(payload)
    assert "SSRN" in html and "Seeking Alpha" in html
    assert "Paper A" in html and "Why TSLA" in html
    assert "kirk" in html and "Timeout" in html
    assert "<style>" not in html       # require inline css only
    assert html.count("<table") >= 1

    assert "## SSRN" in text
    assert "Paper A" in text
    assert "https://ssrn/a" in text


def test_empty_payload_predicate():
    from step2quant.notification.renderer import should_send
    assert should_send(DigestPayload(run_date="x", groups=[], failures=[])) is False
    assert should_send(DigestPayload(run_date="x",
        groups=[DigestGroup(source=SimpleNamespace(name="n"), items=[_article("t","u")])],
        failures=[])) is True


def test_subject_alert_prefix():
    from step2quant.notification.renderer import build_subject
    s = build_subject(date="2026-06-01", count=23, alert=False,
                     template="step2Quant Daily — {date} · {count} new")
    assert s == "step2Quant Daily — 2026-06-01 · 23 new"
    s2 = build_subject(date="2026-06-01", count=23, alert=True,
                      template="step2Quant Daily — {date} · {count} new")
    assert s2.startswith("[ALERT] ")
```

- [ ] **Step 3: Run test, expect failure**

```bash
uv run pytest tests/notification/test_renderer.py -v
```
Expected: ImportError.

- [ ] **Step 4: Implement renderer.py**

```python
# src/step2quant/notification/__init__.py
```

```python
# src/step2quant/notification/renderer.py
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES = Path(__file__).parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=False, lstrip_blocks=False,
)


@dataclass
class DigestGroup:
    source: Any
    items: list[Any]


@dataclass
class DigestFailure:
    source: str
    error_short: str


@dataclass
class DigestPayload:
    run_date: str
    groups: list[DigestGroup] = field(default_factory=list)
    failures: list[DigestFailure] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(len(g.items) for g in self.groups)


def should_send(payload: DigestPayload, empty_policy: str = "skip") -> bool:
    if payload.total == 0 and empty_policy == "skip":
        return False
    return True


def render_digest(payload: DigestPayload) -> tuple[str, str]:
    ctx = {
        "run_date": payload.run_date,
        "groups": payload.groups,
        "failures": payload.failures,
        "total": payload.total,
        "source_count": len(payload.groups),
    }
    html = _env.get_template("digest.html.j2").render(**ctx)
    text = _env.get_template("digest.txt.j2").render(**ctx)
    return html, text


def build_subject(*, date: str, count: int, alert: bool, template: str) -> str:
    body = template.format(date=date, count=count)
    return f"[ALERT] {body}" if alert else body
```

- [ ] **Step 5: Init tests/notification**

```python
# tests/notification/__init__.py
```

- [ ] **Step 6: Run tests, expect pass**

```bash
uv run pytest tests/notification/test_renderer.py -v
```
Expected: 3 passed.

- [ ] **Step 7: Commit**

```bash
git add src/step2quant/notification/ tests/notification/test_renderer.py tests/notification/__init__.py
git commit -m "feat(notification): Jinja2 digest renderer (html + text)"
```

---

## Task 22: EmailSender (SMTP + tenacity)

**Files:**
- Create: `src/step2quant/notification/email.py`
- Create: `tests/notification/test_email.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/notification/test_email.py
from unittest.mock import MagicMock, patch
from step2quant.notification.email import EmailSender, EmailConfig


def _cfg():
    return EmailConfig(host="localhost", port=1025, username="u", password="p",
                       from_addr="bot@x", to_addr="me@x")


def test_send_message_calls_smtp():
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock()
        smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(_cfg()).send(subject="S", html="<p>h</p>", text="t")
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("u", "p")
        smtp.send_message.assert_called_once()
        msg = smtp.send_message.call_args.args[0]
        assert msg["Subject"] == "S"
        assert msg["From"] == "bot@x"
        assert msg["To"] == "me@x"


def test_send_skips_login_when_no_credentials():
    cfg = _cfg(); cfg.username = ""; cfg.password = ""
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock(); smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(cfg).send(subject="S", html="<p>h</p>", text="t")
        smtp.login.assert_not_called()


def test_send_retries_on_smtp_error():
    import smtplib
    calls = {"n": 0}
    def fail_then_ok(*a, **kw):
        calls["n"] += 1
        if calls["n"] < 2:
            raise smtplib.SMTPException("temp")
    cfg = _cfg()
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock()
        smtp.send_message.side_effect = fail_then_ok
        smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(cfg, retries=3, retry_wait=0).send(subject="S", html="h", text="t")
    assert calls["n"] == 2
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/notification/test_email.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement email.py**

```python
# src/step2quant/notification/email.py
from __future__ import annotations
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from tenacity import retry, stop_after_attempt, wait_exponential


@dataclass
class EmailConfig:
    host: str
    port: int
    username: str
    password: str
    from_addr: str
    to_addr: str
    use_starttls: bool = True


class EmailSender:
    def __init__(self, config: EmailConfig, retries: int = 3, retry_wait: float = 2):
        self.cfg = config
        self.retries = retries
        self.retry_wait = retry_wait

    def send(self, *, subject: str, html: str, text: str) -> None:
        retryer = retry(
            stop=stop_after_attempt(self.retries),
            wait=wait_exponential(min=self.retry_wait, max=30),
            reraise=True,
        )
        retryer(self._send_once)(subject=subject, html=html, text=text)

    def _send_once(self, *, subject: str, html: str, text: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.cfg.from_addr
        msg["To"] = self.cfg.to_addr
        msg["List-Unsubscribe"] = f"<mailto:{self.cfg.from_addr}?subject=unsub>"
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")

        with smtplib.SMTP(self.cfg.host, self.cfg.port, timeout=30) as s:
            if self.cfg.use_starttls and self.cfg.port != 25:
                try:
                    s.starttls(context=ssl.create_default_context())
                except smtplib.SMTPNotSupportedError:
                    pass        # mailpit accepts plain
            if self.cfg.username and self.cfg.password:
                s.login(self.cfg.username, self.cfg.password)
            s.send_message(msg)
```

- [ ] **Step 4: Run tests, expect pass**

```bash
uv run pytest tests/notification/test_email.py -v
```
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/notification/email.py tests/notification/test_email.py
git commit -m "feat(notification): SMTP EmailSender with retries"
```

---

## Task 23: Notifier — query, group, atomic mark-as-sent

**Files:**
- Create: `src/step2quant/pipeline/notifier.py`
- Create: `tests/pipeline/test_notifier.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/pipeline/test_notifier.py
from datetime import datetime, UTC
from unittest.mock import MagicMock
from step2quant.core.models import Base, Source, Article
from step2quant.core.db import create_engine_from_url, session_scope
from step2quant.pipeline.notifier import build_digest_payload, run_notifier
from step2quant.notification.email import EmailConfig


def _engine(postgresql):
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    return engine


def test_build_digest_groups_by_source(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s1 = Source(slug="a", name="A", adapter="rss"); s2 = Source(slug="b", name="B", adapter="rss")
        s.add(s1); s.add(s2); s.flush()
        for i, src in enumerate([s1, s1, s2]):
            s.add(Article(source_id=src.id, external_id=f"e{i}",
                          url=f"http://x/{i}", title=f"T{i}",
                          published_at=datetime.now(UTC)))
    with session_scope(engine) as s:
        payload = build_digest_payload(s, max_items=200)
    assert payload.total == 3
    assert len(payload.groups) == 2
    titles_a = [a.title for a in [g for g in payload.groups if g.source.name == "A"][0].items]
    assert len(titles_a) == 2


def test_run_notifier_sends_and_marks(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="a", name="A", adapter="rss"); s.add(src); s.flush()
        for i in range(3):
            s.add(Article(source_id=src.id, external_id=f"e{i}",
                          url=f"http://x/{i}", title=f"T{i}"))
    sender = MagicMock()
    cfg = EmailConfig(host="localhost", port=1025, username="", password="",
                      from_addr="bot@x", to_addr="me@x")
    run_notifier(engine, email_config=cfg, sender_override=sender)
    sender.send.assert_called_once()
    with session_scope(engine) as s:
        unsent = s.query(Article).filter(Article.digest_sent_at.is_(None)).count()
        assert unsent == 0


def test_run_notifier_skips_when_empty(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="a", name="A", adapter="rss"))
    sender = MagicMock()
    cfg = EmailConfig(host="localhost", port=1025, username="", password="",
                      from_addr="bot@x", to_addr="me@x")
    run_notifier(engine, email_config=cfg, sender_override=sender,
                 empty_policy="skip")
    sender.send.assert_not_called()


def test_run_notifier_does_not_mark_when_send_fails(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        src = Source(slug="a", name="A", adapter="rss"); s.add(src); s.flush()
        for i in range(3):
            s.add(Article(source_id=src.id, external_id=f"e{i}",
                          url=f"http://x/{i}", title=f"T{i}"))
    sender = MagicMock()
    sender.send.side_effect = RuntimeError("smtp boom")
    cfg = EmailConfig(host="localhost", port=1025, username="", password="",
                      from_addr="bot@x", to_addr="me@x")
    import pytest
    with pytest.raises(RuntimeError):
        run_notifier(engine, email_config=cfg, sender_override=sender)
    with session_scope(engine) as s:
        unsent = s.query(Article).filter(Article.digest_sent_at.is_(None)).count()
        assert unsent == 3


def test_run_notifier_alerts_when_consecutive_failures_high(postgresql):
    engine = _engine(postgresql)
    with session_scope(engine) as s:
        s.add(Source(slug="ok", name="OK", adapter="rss",
                     consecutive_failures=0))
        s.add(Source(slug="bad", name="Bad", adapter="rss",
                     consecutive_failures=5, last_error="boom"))
        src = s.query(Source).filter_by(slug="ok").one()
        s.add(Article(source_id=src.id, external_id="e", url="u", title="t"))

    sender = MagicMock()
    cfg = EmailConfig(host="localhost", port=1025, username="", password="",
                      from_addr="bot@x", to_addr="me@x")
    run_notifier(engine, email_config=cfg, sender_override=sender, alert_threshold=3)

    subject = sender.send.call_args.kwargs["subject"]
    assert subject.startswith("[ALERT] ")
    html = sender.send.call_args.kwargs["html"]
    assert "Bad" in html and "boom" in html
```

- [ ] **Step 2: Run tests, expect failure**

```bash
uv run pytest tests/pipeline/test_notifier.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement notifier.py**

```python
# src/step2quant/pipeline/notifier.py
from __future__ import annotations
import uuid
from datetime import datetime, UTC, date
from pathlib import Path
from typing import Any
import click
import structlog
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.core.db import session_scope
from step2quant.core.models import Article, Source, DigestRun
from step2quant.notification.renderer import (
    DigestPayload, DigestGroup, DigestFailure,
    render_digest, should_send, build_subject,
)
from step2quant.notification.email import EmailSender, EmailConfig

log = structlog.get_logger()


def build_digest_payload(session: Session, max_items: int) -> DigestPayload:
    rows = (
        session.query(Article)
               .filter(Article.digest_sent_at.is_(None))
               .order_by(Article.source_id, Article.published_at.desc().nullslast())
               .limit(max_items)
               .all()
    )
    by_source: dict[uuid.UUID, list[Article]] = {}
    for a in rows:
        by_source.setdefault(a.source_id, []).append(a)
    groups: list[DigestGroup] = []
    for source_id, items in by_source.items():
        src = session.get(Source, source_id)
        groups.append(DigestGroup(source=src, items=items))
    groups.sort(key=lambda g: g.source.name)
    return DigestPayload(run_date=str(date.today()), groups=groups, failures=[])


def _collect_failures(session: Session, threshold: int) -> tuple[list[DigestFailure], bool]:
    bad = (
        session.query(Source)
               .filter(Source.consecutive_failures > 0)
               .order_by(Source.consecutive_failures.desc())
               .all()
    )
    failures = [DigestFailure(source=s.name, error_short=(s.last_error or "")[:80])
                for s in bad]
    alert = any(s.consecutive_failures >= threshold for s in bad)
    return failures, alert


def run_notifier(
    engine: Engine,
    *,
    email_config: EmailConfig,
    max_items: int = 200,
    empty_policy: str = "skip",
    subject_template: str = "step2Quant Daily — {date} · {count} new",
    alert_threshold: int = 3,
    sender_override: Any | None = None,
) -> None:
    with session_scope(engine) as s:
        payload = build_digest_payload(s, max_items=max_items)
        failures, alert = _collect_failures(s, alert_threshold)
        payload.failures = failures
        article_ids = [a.id for g in payload.groups for a in g.items]

    if not should_send(payload, empty_policy=empty_policy):
        log.info("notifier.empty_digest_skipped",
                 run_date=payload.run_date, failures=len(payload.failures))
        with session_scope(engine) as s:
            s.add(DigestRun(article_count=0, status="empty"))
        return

    html, text = render_digest(payload)
    subject = build_subject(date=payload.run_date, count=payload.total,
                            alert=alert, template=subject_template)

    sender = sender_override or EmailSender(email_config)
    try:
        sender.send(subject=subject, html=html, text=text)
    except Exception as exc:
        log.error("notifier.send_failed", error=str(exc))
        with session_scope(engine) as s:
            s.add(DigestRun(article_count=payload.total, status="failed",
                            error=f"{type(exc).__name__}: {exc}"[:1000]))
        raise

    # Atomicity: mark sent only after send succeeds
    with session_scope(engine) as s:
        s.query(Article).filter(Article.id.in_(article_ids)).update(
            {Article.digest_sent_at: datetime.now(UTC)},
            synchronize_session=False,
        )
        s.add(DigestRun(article_count=payload.total, status="success"))
    log.info("notifier.sent", count=payload.total, alert=alert)


@click.command()
@click.option("--db-url", envvar="STEP2QUANT_DB_URL",
              default="postgresql+psycopg://step2quant:step2quant_dev@localhost:5432/step2quant")
def main(db_url: str) -> None:
    from step2quant.core.logging import configure_logging
    from step2quant.core.config import load_settings
    from step2quant.core.db import create_engine_from_url
    configure_logging()
    settings = load_settings()
    assert settings.email is not None, "config/settings.yaml must define [email]"
    cfg = EmailConfig(
        host=settings.email.host, port=settings.email.port,
        username=settings.email.username, password=settings.email.password,
        from_addr=settings.email.from_addr, to_addr=settings.email.to_addr,
    )
    engine = create_engine_from_url(db_url)
    run_notifier(
        engine,
        email_config=cfg,
        max_items=settings.notifier.max_per_digest,
        empty_policy=settings.notifier.empty_digest_policy,
        subject_template=settings.email.subject_template,
        alert_threshold=settings.notifier.alert_threshold,
    )


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run notifier tests, expect pass**

```bash
uv run pytest tests/pipeline/test_notifier.py -v
```
Expected: 5 passed.

- [ ] **Step 5: Smoke-run against mailpit**

```bash
uv run python -m step2quant.pipeline.notifier
```

Open `http://localhost:8025` (mailpit UI). Expected: one email "step2Quant Daily — YYYY-MM-DD · N new" with sources grouped.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/pipeline/notifier.py tests/pipeline/test_notifier.py
git commit -m "feat(notifier): query → render → SMTP send with atomic mark-as-sent"
```

---

## Task 24: future/ — Protocols and README for downstream modules

**Files:**
- Create: `src/step2quant/future/__init__.py`
- Create: `src/step2quant/future/interfaces.py`
- Create: `src/step2quant/future/README.md`
- Create: `tests/test_future_interfaces.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_future_interfaces.py
from step2quant.future.interfaces import (
    ArticleProcessor, AiResult, StrategyEmitter, Backtester, Reporter,
)
import uuid


def test_dummy_satisfies_article_processor():
    class Dummy:
        def process(self, article_id: uuid.UUID): return None
    d: ArticleProcessor = Dummy()
    assert d.process(uuid.uuid4()) is None


def test_protocols_exist_and_are_importable():
    for p in (ArticleProcessor, AiResult, StrategyEmitter, Backtester, Reporter):
        assert p.__name__ in {"ArticleProcessor", "AiResult", "StrategyEmitter",
                              "Backtester", "Reporter"}
```

- [ ] **Step 2: Run test, expect failure**

```bash
uv run pytest tests/test_future_interfaces.py -v
```
Expected: ImportError.

- [ ] **Step 3: Implement future package**

```python
# src/step2quant/future/__init__.py
```

```python
# src/step2quant/future/interfaces.py
"""
Protocols for downstream pipeline modules.

This module defines contracts only — no implementations live here.
Downstream modules (ai_processor / strategy_emitter / backtester / reporter)
implement these Protocols. Grep this file to discover all reserved hook points.

See ../future/README.md for the integration model.
"""
from __future__ import annotations
from typing import Protocol
from uuid import UUID


class AiResult(Protocol):
    """Module 2 output — consumed by Module 3 and persisted in articles.raw_meta or strategies.spec."""
    summary: str
    topics: list[str]
    sentiment: float
    candidate_strategy_signals: list[dict]


class ArticleProcessor(Protocol):
    """Module 2 — AI analysis."""
    def process(self, article_id: UUID) -> AiResult | None: ...


class StrategyEmitter(Protocol):
    """Module 3 — convert AI signals into a Strategy row, return its id (or None to skip)."""
    def emit(self, ai_result: AiResult) -> UUID | None: ...


class Backtester(Protocol):
    """Module 4 — run a strategy and return a Backtest row id."""
    def run(self, strategy_id: UUID) -> UUID: ...


class Reporter(Protocol):
    """Module 5 — render a report blob (PDF bytes / HTML) for a backtest."""
    def render(self, backtest_id: UUID) -> bytes: ...
```

```markdown
<!-- src/step2quant/future/README.md -->
# Downstream Module Integration

This module (`step2quant.future`) is a documentation + contracts package. It contains
**no runtime logic** — just `Protocol` definitions for the next four modules in the
pipeline.

## Pipeline view

| Module | Entry point | Reads | Writes |
|---|---|---|---|
| 1 (this) | `pipeline.collector` | `sources.yaml` | `articles.*`, `sources.*` |
| 1 (this) | `pipeline.notifier`  | `articles WHERE digest_sent_at IS NULL` | `articles.digest_sent_at`, `digest_runs` |
| 2 (AI)   | `pipeline.ai_processor` | `articles WHERE ai_processed_at IS NULL` | `articles.ai_processed_at`, `articles.raw_meta['ai']` |
| 3 (strat)| `pipeline.strategy_emitter` | `articles WHERE strategy_id IS NULL AND ai_processed_at IS NOT NULL` | `strategies.*`, `articles.strategy_id` |
| 4 (bt)   | `pipeline.backtester` | `strategies WHERE …` | `backtests.*`, `articles.backtest_id` |
| 5 (rep)  | `pipeline.reporter`   | `backtests WHERE …` | `reports.*`, `articles.report_id` |

## Coupling rules

- `pipeline/*.py` files **must not import each other**. Shared code lives in `core/`.
- All inter-module communication is via Postgres columns.
- Adding a new module = one new file in `pipeline/` + one new launchd plist + one new config section. Do not modify earlier modules' code.

## Why Protocols?

- Static documentation: `grep -r ArticleProcessor src/` lists everything depending on the contract.
- IDE / mypy contracts: when Module 2 is implemented, mypy will catch signature drift between the spec and the implementation.
- No runtime dependency: importing `future.interfaces` is free; no module is required at import time.
```

- [ ] **Step 4: Run test, expect pass**

```bash
uv run pytest tests/test_future_interfaces.py -v
```
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/future/ tests/test_future_interfaces.py
git commit -m "feat(future): Protocols for AI / strategy / backtest / reporter modules"
```

---

## Task 25: launchd plists + install script

**Files:**
- Create: `scripts/launchd/com.step2quant.collector.plist`
- Create: `scripts/launchd/com.step2quant.notifier.plist`
- Create: `scripts/launchd/com.step2quant.healthcheck.plist`
- Create: `scripts/launchd/install.sh`

- [ ] **Step 1: Create collector plist**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.step2quant.collector</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/leoceasar/Documents/projects/step2Quant/.venv/bin/python</string>
        <string>-m</string>
        <string>step2quant.pipeline.collector</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/leoceasar/Documents/projects/step2Quant</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>STEP2QUANT_ENV</key>
        <string>prod</string>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin</string>
    </dict>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key><integer>6</integer>
        <key>Minute</key><integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/collector.out.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/collector.err.log</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
```

- [ ] **Step 2: Create notifier plist**

Same as collector, but: `Label = com.step2quant.notifier`, module = `step2quant.pipeline.notifier`, `Minute = 15`, log filenames `notifier.{out,err}.log`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.step2quant.notifier</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/leoceasar/Documents/projects/step2Quant/.venv/bin/python</string>
        <string>-m</string>
        <string>step2quant.pipeline.notifier</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/leoceasar/Documents/projects/step2Quant</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>STEP2QUANT_ENV</key>
        <string>prod</string>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin</string>
    </dict>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key><integer>6</integer>
        <key>Minute</key><integer>15</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/notifier.out.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/notifier.err.log</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
```

- [ ] **Step 3: Create healthcheck plist (weekly Sunday 09:00)**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.step2quant.healthcheck</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/leoceasar/Documents/projects/step2Quant/.venv/bin/pytest</string>
        <string>-m</string>
        <string>health</string>
        <string>tests/health/</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/leoceasar/Documents/projects/step2Quant</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key><integer>0</integer>
        <key>Hour</key><integer>9</integer>
        <key>Minute</key><integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/healthcheck.out.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/leoceasar/Library/Logs/step2quant/healthcheck.err.log</string>
</dict>
</plist>
```

- [ ] **Step 4: Create install.sh**

```bash
#!/bin/bash
# scripts/launchd/install.sh
set -euo pipefail

LA="$HOME/Library/LaunchAgents"
LOG_DIR="$HOME/Library/Logs/step2quant"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$LOG_DIR"

for plist in "$SCRIPT_DIR"/com.step2quant.*.plist; do
    name=$(basename "$plist")
    cp "$plist" "$LA/$name"
    launchctl unload "$LA/$name" 2>/dev/null || true
    launchctl load "$LA/$name"
    echo "loaded: $name"
done

echo
echo "Active step2Quant agents:"
launchctl list | grep step2quant || true
echo
echo "Trigger a manual run with:"
echo "  launchctl start com.step2quant.collector"
echo "  launchctl start com.step2quant.notifier"
```

- [ ] **Step 5: Make executable and dry-run**

```bash
chmod +x scripts/launchd/install.sh
./scripts/launchd/install.sh
launchctl list | grep step2quant
```
Expected: three lines printed (collector, notifier, healthcheck).

- [ ] **Step 6: Manually trigger collector to confirm**

```bash
launchctl start com.step2quant.collector
sleep 5
tail -20 ~/Library/Logs/step2quant/collector.out.log
```
Expected: JSON log lines, no traceback.

- [ ] **Step 7: Commit**

```bash
git add scripts/launchd/
git commit -m "feat(scheduling): launchd plists for collector/notifier/healthcheck + installer"
```

---

## Task 26: Health check tests

**Files:**
- Create: `tests/health/__init__.py`
- Create: `tests/health/test_sources_alive.py`

- [ ] **Step 1: Implement health test**

```python
# tests/health/__init__.py
```

```python
# tests/health/test_sources_alive.py
"""
Health check — runs weekly via launchd. Each enabled source must produce at least
one item. A failure here means the source changed structure or moved.
"""
from pathlib import Path
import pytest
from step2quant.core.source_loader import load_sources_from_yaml
from step2quant.adapters import build_adapter
from step2quant.adapters.base import SourceState
from step2quant.fetching.client import FetchClient
from step2quant.fetching.browser import BrowserFetcher
from step2quant.pipeline.collector import dispatch_fetch_for_source

SOURCES = [
    d for d in load_sources_from_yaml(Path("config/sources.yaml"))
    if d.enabled
]


@pytest.mark.health
@pytest.mark.parametrize("source_def", SOURCES, ids=[s.slug for s in SOURCES])
def test_source_yields_articles(source_def):
    params = dict(source_def.params or {})
    if source_def.url and "url" not in params:
        params["url"] = source_def.url
    adapter = build_adapter(source_def.adapter, **params)
    http = FetchClient(min_delay=0, max_delay=0)
    browser = BrowserFetcher()
    try:
        items = list(dispatch_fetch_for_source(
            http, browser, adapter, SourceState(),
            prefers_browser=False,
        ))
        assert len(items) > 0, f"{source_def.slug} returned 0 items"
    finally:
        http.close()
        browser.close()
```

- [ ] **Step 2: Run health checks (this is the once-a-week run; expected to take 1–3 min)**

```bash
uv run pytest tests/health/ -m health -v
```
Expected: most sources pass. Failures here indicate selectors need updating — disable the source in `config/sources.yaml` until fixed, then re-run.

- [ ] **Step 3: Commit**

```bash
git add tests/health/
git commit -m "test(health): per-source weekly liveness checks"
```

---

## Task 27: README with full setup instructions

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README**

```markdown
# step2Quant

Personal pipeline turning trading ideas → executable strategies. **Module 1** (this codebase) collects daily trading-idea sources into Postgres and emails a digest. Future modules (AI analysis, strategy extraction, backtest, report) integrate via the same `articles` table.

## Quick start

```bash
# 1. Clone + install
git clone <repo> step2Quant && cd step2Quant
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
uv run playwright install chromium

# 2. Start dev services (Postgres + mailpit)
docker compose -f scripts/dev/docker-compose.yml up -d

# 3. Secrets
cp config/secrets.env.example config/secrets.env
# Edit config/secrets.env to add your real SMTP/Postgres credentials.

# 4. Apply DB migrations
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
- `com.step2quant.notifier` daily 06:15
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

## Architecture

See `docs/superpowers/specs/2026-06-01-subscription-module-design.md` for the full design.

Three-stage event-driven pipeline. `articles` table is the central ledger; each downstream module owns one nullable column (`digest_sent_at` here, `ai_processed_at` for Module 2, etc.). Downstream modules consume the same table via their own state columns — see `src/step2quant/future/README.md`.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README with setup, launchd install, adding sources"
```

---

## Task 28: Full-suite verification + acceptance criteria check

- [ ] **Step 1: Run all tests with coverage**

```bash
uv run pytest --cov=src/step2quant --cov-report=term-missing -m "not e2e and not health"
```
Expected:
- Total tests: ~40+ passed
- Overall coverage ≥ 85%
- Per-module: adapters ≥ 95%, fetching ≥ 90%, notification ≥ 90%, pipeline ≥ 85%

- [ ] **Step 2: Check each acceptance criterion from the spec**

Run each manually and confirm:

| # | Criterion | How to verify |
|---|---|---|
| 1 | `launchctl load` succeeds | `launchctl list \| grep step2quant` shows 3 agents |
| 2 | Collector populates `articles` from ≥10 sources | `psql ... -c "SELECT COUNT(DISTINCT source_id) FROM articles;"` ≥ 10 |
| 3 | Notifier sends grouped digest | mailpit UI shows one email with `## <source>` sections |
| 4 | Re-run produces no duplicates | run collector twice; `SELECT COUNT(*) FROM articles GROUP BY source_id, external_id HAVING COUNT(*)>1;` returns no rows |
| 5 | SMTP failure preserves pending state | Stop mailpit; run notifier; expect exception; `SELECT COUNT(*) FROM articles WHERE digest_sent_at IS NULL;` unchanged |
| 6 | YAML-only new source works | Add entry to `sources.yaml`; run collector; new rows appear |
| 7 | Coverage ≥ 85% | See step 1 |
| 8 | `future/interfaces.py` exists with referenced Protocols | `grep -E "class (ArticleProcessor\|AiResult\|StrategyEmitter\|Backtester\|Reporter)" src/step2quant/future/interfaces.py` shows 5 lines |

- [ ] **Step 3: Final lint + type check**

```bash
uv run ruff check src/ tests/
uv run mypy src/step2quant/ --ignore-missing-imports || true
```
Expected: ruff clean; mypy may warn on third-party gaps but no errors in our code.

- [ ] **Step 4: Final commit if any fixes needed**

```bash
git status
# only commit if there are real changes
```

---

## Coverage of spec sections

| Spec section | Implemented in tasks |
|---|---|
| §1 Context & goals | (no code — informs all tasks) |
| §2 Three-stage architecture | Tasks 17, 19, 20, 23 |
| §3 Directory layout | Task 1 + the file structure above |
| §4 Data model | Tasks 5, 6 |
| §5 Source adapter interface | Tasks 8–12 |
| §6 Anti-blocking layer | Tasks 13, 14 |
| §7 Email push | Tasks 21, 22, 23 |
| §8 launchd + observability | Tasks 4 (logging), 18 (DB-layer observability), 23 (alert subject), 25 |
| §9 Downstream integration | Tasks 5 (skeleton tables + state columns), 24 |
| §10 Testing strategy | Each task has TDD steps; Task 26 covers health; Task 28 covers coverage gate |
| §11 Open questions | Resolved: Postgres via docker (Task 2); first-run bootstrap accepts large initial digest (truncated by `max_per_digest` in Task 23) |
| §12 Out-of-scope | Confirmed not implemented |
| §13 Acceptance criteria | Task 28 |

---

*End of plan.*

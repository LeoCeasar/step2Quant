# Knowledge Card + Daily Feed Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an interactive Web console to step2Quant — a three-level financial knowledge base (domain → topic → card) plus a read-only daily feed over collected articles, with a bridge linking articles and strategies to cards.

**Architecture:** A new `step2quant.web` FastAPI package (depends on `core/` only, never `pipeline/`) exposes a JSON API with two routers — `knowledge` (full CRUD) and `feed` (read-only over `articles`/`sources`). A Vue 3 + Vite SPA in `frontend/` consumes the API; in production FastAPI serves the built SPA via `StaticFiles`. Four new Postgres tables plus a `knowledge_cards.strategy_id` FK link cards to collected articles and executable strategies.

**Tech Stack:** Python 3.12, SQLAlchemy 2.0, Alembic, FastAPI, uvicorn, Pydantic v2, pytest + pytest-postgresql; Vue 3, Vite, vue-router, markdown-it.

---

## Spec reference

Design spec: `docs/superpowers/specs/2026-06-04-knowledge-card-module-design.md`

## File Structure

**Backend (created):**
- `src/step2quant/web/__init__.py` — package marker
- `src/step2quant/web/schemas.py` — Pydantic request/response DTOs
- `src/step2quant/web/repository.py` — pure SQLAlchemy queries (knowledge CRUD/search + read-only feed)
- `src/step2quant/web/service.py` — business logic (slugify, validation, linking, assembling card detail)
- `src/step2quant/web/api.py` — FastAPI app, DB-session dependency, both routers, StaticFiles mount
- `src/step2quant/web/__main__.py` — uvicorn entrypoint

**Backend (modified):**
- `src/step2quant/core/models.py` — add 4 models
- `migrations/versions/002_knowledge_cards.py` — new migration
- `pyproject.toml` — add `fastapi`, `uvicorn`; add console script

**Backend tests (created):**
- `tests/web/__init__.py`
- `tests/web/conftest.py` — engine + TestClient fixtures with session override
- `tests/web/test_repository.py`
- `tests/web/test_service.py`
- `tests/web/test_knowledge_api.py`
- `tests/web/test_feed_api.py`

**Frontend (created):**
- `frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`
- `frontend/src/main.js`, `frontend/src/router.js`, `frontend/src/api.js`, `frontend/src/App.vue`
- `frontend/src/views/{KnowledgeHome,TopicCards,CardDetail,CardEditor,FeedList}.vue`
- `frontend/src/components/{DomainTree,ArticleLinkPicker}.vue`
- `frontend/src/__tests__/smoke.test.js`

**Docs (created):**
- `CLAUDE.md`

---

## Phase 1 — Data model & migration

### Task 1: Add the four knowledge models

**Files:**
- Modify: `src/step2quant/core/models.py`
- Test: `tests/test_models.py` (append)

- [ ] **Step 1: Write the failing test**

Append to `tests/test_models.py`:

```python
def test_knowledge_hierarchy_persists(postgresql):
    from step2quant.core.models import (
        CardArticleLink,
        KnowledgeCard,
        KnowledgeDomain,
        KnowledgeTopic,
    )
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        dom = KnowledgeDomain(slug="basics", name="基础知识")
        s.add(dom)
        s.flush()
        topic = KnowledgeTopic(domain_id=dom.id, slug="greeks", name="期权希腊字母")
        s.add(topic)
        s.flush()
        card = KnowledgeCard(
            topic_id=topic.id,
            slug="delta",
            title="Delta",
            body_md="# Delta\nrate of change",
        )
        s.add(card)
        s.commit()
        assert card.card_type == "basic"
        assert card.structured == {}
        assert card.strategy_id is None
        assert card.created_at is not None


def test_card_topic_slug_unique(postgresql):
    import pytest
    from sqlalchemy.exc import IntegrityError

    from step2quant.core.models import KnowledgeCard, KnowledgeDomain, KnowledgeTopic
    url = f"postgresql+psycopg://{postgresql.info.user}:@{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        dom = KnowledgeDomain(slug="d", name="D")
        s.add(dom)
        s.flush()
        topic = KnowledgeTopic(domain_id=dom.id, slug="t", name="T")
        s.add(topic)
        s.flush()
        s.add(KnowledgeCard(topic_id=topic.id, slug="x", title="A", body_md="a"))
        s.commit()
        s.add(KnowledgeCard(topic_id=topic.id, slug="x", title="B", body_md="b"))
        with pytest.raises(IntegrityError):
            s.commit()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_models.py::test_knowledge_hierarchy_persists -v`
Expected: FAIL with `ImportError: cannot import name 'KnowledgeDomain'`

- [ ] **Step 3: Add the models**

Append to `src/step2quant/core/models.py` (the `Enum`, `Integer`, `Text`, `ForeignKey`, `UniqueConstraint`, `func`, `JSONB`, `UUID` imports already exist at the top of the file):

```python
class KnowledgeDomain(Base):
    __tablename__ = "knowledge_domains"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class KnowledgeTopic(Base):
    __tablename__ = "knowledge_topics"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_domains.id"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    __table_args__ = (
        UniqueConstraint("domain_id", "slug", name="uq_topic_domain_slug"),
    )


class KnowledgeCard(Base):
    __tablename__ = "knowledge_cards"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    topic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_topics.id"), nullable=False
    )
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body_md: Mapped[str] = mapped_column(Text, nullable=False)
    card_type: Mapped[str] = mapped_column(
        Enum("basic", "strategy", name="card_type"), default="basic", nullable=False
    )
    structured: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    strategy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    __table_args__ = (
        UniqueConstraint("topic_id", "slug", name="uq_card_topic_slug"),
    )


class CardArticleLink(Base):
    __tablename__ = "card_article_links"
    card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_cards.id"), primary_key=True
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("articles.id"), primary_key=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_models.py -v`
Expected: PASS (all model tests)

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/core/models.py tests/test_models.py
git commit -m "feat(models): knowledge domain/topic/card + article link tables"
```

---

### Task 2: Alembic migration for the new tables

**Files:**
- Create: `migrations/versions/002_knowledge_cards.py`

- [ ] **Step 1: Write the migration**

Create `migrations/versions/002_knowledge_cards.py`:

```python
"""knowledge cards

Revision ID: 002
Revises: 001
Create Date: 2026-06-04 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, Sequence[str], None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "knowledge_domains",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "knowledge_topics",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("domain_id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["domain_id"], ["knowledge_domains.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("domain_id", "slug", name="uq_topic_domain_slug"),
    )
    op.create_table(
        "knowledge_cards",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("topic_id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body_md", sa.Text(), nullable=False),
        sa.Column("card_type", sa.Enum("basic", "strategy", name="card_type"), nullable=False),
        sa.Column("structured", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("strategy_id", sa.UUID(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["topic_id"], ["knowledge_topics.id"]),
        sa.ForeignKeyConstraint(["strategy_id"], ["strategies.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("topic_id", "slug", name="uq_card_topic_slug"),
    )
    op.create_table(
        "card_article_links",
        sa.Column("card_id", sa.UUID(), nullable=False),
        sa.Column("article_id", sa.UUID(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["card_id"], ["knowledge_cards.id"]),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.PrimaryKeyConstraint("card_id", "article_id"),
    )


def downgrade() -> None:
    op.drop_table("card_article_links")
    op.drop_table("knowledge_cards")
    op.drop_table("knowledge_topics")
    op.drop_table("knowledge_domains")
    sa.Enum(name="card_type").drop(op.get_bind(), checkfirst=True)
```

- [ ] **Step 2: Verify the migration applies and reverses**

Run (against the dev DB from README step 4):
```bash
export STEP2QUANT_DB_URL='postgresql+psycopg://step2quant:step2quant_dev@localhost:5433/step2quant'
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic upgrade head
```
Expected: each command exits 0; `upgrade` logs `Running upgrade 001 -> 002`.

- [ ] **Step 3: Commit**

```bash
git add migrations/versions/002_knowledge_cards.py
git commit -m "feat(migrations): knowledge cards schema (rev 002)"
```

---

## Phase 2 — Backend dependencies & test harness

### Task 3: Add FastAPI dependencies and console script

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add runtime deps**

In `pyproject.toml`, inside `[project].dependencies`, add after `"click>=8.1",`:

```toml
  "fastapi>=0.111",
  "uvicorn[standard]>=0.30",
```

- [ ] **Step 2: Add the console script**

In `[project.scripts]`, add after the notifier line:

```toml
step2quant-web       = "step2quant.web.__main__:main"
```

- [ ] **Step 3: Sync and verify import**

Run:
```bash
uv sync
uv run python -c "import fastapi, uvicorn; print(fastapi.__version__)"
```
Expected: prints a version string (>= 0.111), exit 0.

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build: add fastapi + uvicorn for web console"
```

---

### Task 4: Create the `web` package and test conftest

**Files:**
- Create: `src/step2quant/web/__init__.py`
- Create: `tests/web/__init__.py`
- Create: `tests/web/conftest.py`

- [ ] **Step 1: Create empty package markers**

Create `src/step2quant/web/__init__.py`:

```python
```

Create `tests/web/__init__.py`:

```python
```

- [ ] **Step 2: Create the test conftest**

Create `tests/web/conftest.py`:

```python
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from step2quant.core.models import Base


@pytest.fixture
def engine(postgresql):
    url = (
        f"postgresql+psycopg://{postgresql.info.user}:@"
        f"{postgresql.info.host}:{postgresql.info.port}/{postgresql.info.dbname}"
    )
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    return eng


@pytest.fixture
def session(engine):
    s = Session(engine)
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client(engine):
    """FastAPI TestClient with the DB session overridden to the test engine."""
    from fastapi.testclient import TestClient

    from step2quant.web.api import create_app, get_session

    def _override():
        s = Session(engine)
        try:
            yield s
            s.commit()
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app = create_app()
    app.dependency_overrides[get_session] = _override
    return TestClient(app)
```

- [ ] **Step 3: Commit**

```bash
git add src/step2quant/web/__init__.py tests/web/__init__.py tests/web/conftest.py
git commit -m "test(web): package skeleton + DB-overriding TestClient fixture"
```

---

## Phase 3 — Repository layer (pure queries)

### Task 5: Domain & topic repository functions

**Files:**
- Create: `src/step2quant/web/repository.py`
- Test: `tests/web/test_repository.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_repository.py`:

```python
from step2quant.core.models import KnowledgeDomain, KnowledgeTopic
from step2quant.web import repository as repo


def test_create_and_list_domains(session):
    d = repo.create_domain(session, slug="basics", name="基础知识", description=None, sort_order=0)
    session.flush()
    assert isinstance(d, KnowledgeDomain)
    rows = repo.list_domains(session)
    assert [r.slug for r in rows] == ["basics"]


def test_topics_scoped_to_domain(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    assert isinstance(t, KnowledgeTopic)
    rows = repo.list_topics_for_domain(session, d.id)
    assert [r.slug for r in rows] == ["t"]
    assert repo.get_domain_by_slug(session, "d").id == d.id
    assert repo.get_domain_by_slug(session, "missing") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_repository.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'step2quant.web.repository'`

- [ ] **Step 3: Create the repository with domain/topic functions**

Create `src/step2quant/web/repository.py`:

```python
"""Pure SQLAlchemy queries for the web console. No business logic, no HTTP."""
from __future__ import annotations

from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from step2quant.core.models import (
    Article,
    Backtest,
    CardArticleLink,
    KnowledgeCard,
    KnowledgeDomain,
    KnowledgeTopic,
    Source,
)

# --- domains ---

def list_domains(s: Session) -> list[KnowledgeDomain]:
    return list(
        s.scalars(select(KnowledgeDomain).order_by(KnowledgeDomain.sort_order, KnowledgeDomain.name))
    )


def get_domain(s: Session, domain_id: UUID) -> KnowledgeDomain | None:
    return s.get(KnowledgeDomain, domain_id)


def get_domain_by_slug(s: Session, slug: str) -> KnowledgeDomain | None:
    return s.scalars(select(KnowledgeDomain).where(KnowledgeDomain.slug == slug)).first()


def create_domain(s: Session, *, slug: str, name: str, description: str | None, sort_order: int) -> KnowledgeDomain:
    d = KnowledgeDomain(slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(d)
    return d


def delete_domain(s: Session, domain_id: UUID) -> None:
    d = s.get(KnowledgeDomain, domain_id)
    if d is not None:
        s.delete(d)


# --- topics ---

def list_topics_for_domain(s: Session, domain_id: UUID) -> list[KnowledgeTopic]:
    return list(
        s.scalars(
            select(KnowledgeTopic)
            .where(KnowledgeTopic.domain_id == domain_id)
            .order_by(KnowledgeTopic.sort_order, KnowledgeTopic.name)
        )
    )


def get_topic(s: Session, topic_id: UUID) -> KnowledgeTopic | None:
    return s.get(KnowledgeTopic, topic_id)


def create_topic(s: Session, *, domain_id: UUID, slug: str, name: str, description: str | None, sort_order: int) -> KnowledgeTopic:
    t = KnowledgeTopic(domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(t)
    return t


def delete_topic(s: Session, topic_id: UUID) -> None:
    t = s.get(KnowledgeTopic, topic_id)
    if t is not None:
        s.delete(t)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/web/test_repository.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/repository.py tests/web/test_repository.py
git commit -m "feat(web): domain/topic repository queries"
```

---

### Task 6: Card, link, strategy & feed repository functions

**Files:**
- Modify: `src/step2quant/web/repository.py`
- Test: `tests/web/test_repository.py` (append)

- [ ] **Step 1: Write the failing test**

Append to `tests/web/test_repository.py`:

```python
from datetime import UTC, datetime

from step2quant.core.models import Article, Source, Strategy


def _seed_topic(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    return t


def test_card_crud_and_search(session):
    t = _seed_topic(session)
    c = repo.create_card(
        session, topic_id=t.id, slug="ma", title="Moving Average",
        body_md="trend following with MA", card_type="strategy",
        structured={"market": "equities"}, sort_order=0,
    )
    session.flush()
    assert repo.list_cards_for_topic(session, t.id)[0].id == c.id
    assert repo.get_card(session, c.id).title == "Moving Average"
    hits = repo.search_cards(session, "trend")
    assert [h.id for h in hits] == [c.id]
    assert repo.search_cards(session, "nomatch") == []


def test_article_links_and_strategy(session):
    t = _seed_topic(session)
    c = repo.create_card(
        session, topic_id=t.id, slug="x", title="X", body_md="b",
        card_type="basic", structured={}, sort_order=0,
    )
    src = Source(slug="s", name="S", adapter="rss")
    session.add(src)
    session.flush()
    art = Article(source_id=src.id, external_id="e1", url="http://u", title="Paper")
    session.add(art)
    strat = Strategy(name="MA", spec={})
    session.add(strat)
    session.flush()

    repo.add_article_link(session, card_id=c.id, article_id=art.id, note="source")
    session.flush()
    links = repo.list_article_links(session, c.id)
    assert [a.id for a in links] == [art.id]

    repo.remove_article_link(session, card_id=c.id, article_id=art.id)
    session.flush()
    assert repo.list_article_links(session, c.id) == []

    repo.set_card_strategy(session, c.id, strat.id)
    session.flush()
    assert repo.get_card(session, c.id).strategy_id == strat.id


def test_feed_queries(session):
    src = Source(slug="s", name="S", adapter="rss")
    session.add(src)
    session.flush()
    a1 = Article(source_id=src.id, external_id="1", url="http://1", title="Alpha",
                 published_at=datetime(2026, 6, 4, 9, tzinfo=UTC))
    a2 = Article(source_id=src.id, external_id="2", url="http://2", title="Beta",
                 published_at=datetime(2026, 6, 3, 9, tzinfo=UTC))
    session.add_all([a1, a2])
    session.flush()

    all_rows = repo.list_articles(session, on_date=None, source_slug=None, q=None, limit=50, offset=0)
    assert {r.title for r in all_rows} == {"Alpha", "Beta"}

    day = repo.list_articles(session, on_date=date(2026, 6, 4), source_slug=None, q=None, limit=50, offset=0)
    assert [r.title for r in day] == ["Alpha"]

    by_q = repo.list_articles(session, on_date=None, source_slug=None, q="bet", limit=50, offset=0)
    assert [r.title for r in by_q] == ["Beta"]

    assert [s.slug for s in repo.list_sources(session)] == ["s"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_repository.py -k "card_crud or article_links or feed" -v`
Expected: FAIL with `AttributeError: module ... has no attribute 'create_card'`

- [ ] **Step 3: Add card / link / strategy / feed functions**

Append to `src/step2quant/web/repository.py`:

```python
# --- cards ---

def list_cards_for_topic(s: Session, topic_id: UUID) -> list[KnowledgeCard]:
    return list(
        s.scalars(
            select(KnowledgeCard)
            .where(KnowledgeCard.topic_id == topic_id)
            .order_by(KnowledgeCard.sort_order, KnowledgeCard.title)
        )
    )


def get_card(s: Session, card_id: UUID) -> KnowledgeCard | None:
    return s.get(KnowledgeCard, card_id)


def create_card(
    s: Session,
    *,
    topic_id: UUID,
    slug: str,
    title: str,
    body_md: str,
    card_type: str,
    structured: dict,
    sort_order: int,
) -> KnowledgeCard:
    c = KnowledgeCard(
        topic_id=topic_id,
        slug=slug,
        title=title,
        body_md=body_md,
        card_type=card_type,
        structured=structured,
        sort_order=sort_order,
    )
    s.add(c)
    return c


def delete_card(s: Session, card_id: UUID) -> None:
    c = s.get(KnowledgeCard, card_id)
    if c is not None:
        s.delete(c)


def search_cards(s: Session, q: str) -> list[KnowledgeCard]:
    like = f"%{q}%"
    return list(
        s.scalars(
            select(KnowledgeCard)
            .where(or_(KnowledgeCard.title.ilike(like), KnowledgeCard.body_md.ilike(like)))
            .order_by(KnowledgeCard.title)
        )
    )


# --- card <-> article links ---

def add_article_link(s: Session, *, card_id: UUID, article_id: UUID, note: str | None) -> None:
    s.add(CardArticleLink(card_id=card_id, article_id=article_id, note=note))


def remove_article_link(s: Session, *, card_id: UUID, article_id: UUID) -> None:
    link = s.get(CardArticleLink, {"card_id": card_id, "article_id": article_id})
    if link is not None:
        s.delete(link)


def list_article_links(s: Session, card_id: UUID) -> list[Article]:
    return list(
        s.scalars(
            select(Article)
            .join(CardArticleLink, CardArticleLink.article_id == Article.id)
            .where(CardArticleLink.card_id == card_id)
            .order_by(Article.published_at.desc().nullslast())
        )
    )


# --- card <-> strategy ---

def set_card_strategy(s: Session, card_id: UUID, strategy_id: UUID | None) -> None:
    c = s.get(KnowledgeCard, card_id)
    if c is not None:
        c.strategy_id = strategy_id


def list_backtests_for_strategy(s: Session, strategy_id: UUID) -> list[Backtest]:
    return list(
        s.scalars(
            select(Backtest)
            .where(Backtest.strategy_id == strategy_id)
            .order_by(Backtest.ran_at.desc())
        )
    )


# --- feed (read-only) ---

def list_sources(s: Session) -> list[Source]:
    return list(s.scalars(select(Source).order_by(Source.name)))


def get_article(s: Session, article_id: UUID) -> Article | None:
    return s.get(Article, article_id)


def list_articles(
    s: Session,
    *,
    on_date: date | None,
    source_slug: str | None,
    q: str | None,
    limit: int,
    offset: int,
) -> list[Article]:
    stmt = select(Article)
    if on_date is not None:
        start = datetime.combine(on_date, time.min)
        end = datetime.combine(on_date, time.max)
        stmt = stmt.where(Article.published_at >= start, Article.published_at <= end)
    if source_slug is not None:
        stmt = stmt.join(Source, Source.id == Article.source_id).where(Source.slug == source_slug)
    if q:
        stmt = stmt.where(Article.title.ilike(f"%{q}%"))
    stmt = stmt.order_by(Article.published_at.desc().nullslast(), Article.fetched_at.desc())
    stmt = stmt.limit(limit).offset(offset)
    return list(s.scalars(stmt))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/web/test_repository.py -v`
Expected: PASS (all repository tests)

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/repository.py tests/web/test_repository.py
git commit -m "feat(web): card/link/strategy/feed repository queries"
```

---

## Phase 4 — Schemas & service layer

### Task 7: Pydantic schemas

**Files:**
- Create: `src/step2quant/web/schemas.py`
- Test: `tests/web/test_service.py` (created here; imports schemas)

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_service.py`:

```python
from step2quant.web import schemas


def test_card_create_defaults():
    payload = schemas.CardCreate(title="Hello World", body_md="x")
    assert payload.card_type == "basic"
    assert payload.structured == {}
    assert payload.slug is None  # optional; service will derive it


def test_domain_create_requires_name():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        schemas.DomainCreate(name="")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'step2quant.web.schemas'`

- [ ] **Step 3: Create the schemas**

Create `src/step2quant/web/schemas.py`:

```python
"""Pydantic request/response DTOs for the web console API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

CardType = Literal["basic", "strategy"]


# --- requests ---

class DomainCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    slug: str | None = Field(default=None, max_length=64)
    description: str | None = None
    sort_order: int = 0


class TopicCreate(BaseModel):
    domain_id: UUID
    name: str = Field(min_length=1, max_length=128)
    slug: str | None = Field(default=None, max_length=64)
    description: str | None = None
    sort_order: int = 0


class CardCreate(BaseModel):
    topic_id: UUID | None = None
    title: str = Field(min_length=1)
    body_md: str
    slug: str | None = Field(default=None, max_length=64)
    card_type: CardType = "basic"
    structured: dict = Field(default_factory=dict)
    sort_order: int = 0


class CardUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    body_md: str | None = None
    card_type: CardType | None = None
    structured: dict | None = None
    sort_order: int | None = None


class ArticleLinkCreate(BaseModel):
    article_id: UUID
    note: str | None = None


class StrategyLink(BaseModel):
    strategy_id: UUID | None = None


# --- responses ---

class DomainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    slug: str
    name: str
    description: str | None
    sort_order: int


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    domain_id: UUID
    slug: str
    name: str
    description: str | None
    sort_order: int


class ArticleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_id: UUID
    title: str
    url: str
    published_at: datetime | None
    digest_sent_at: datetime | None


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    slug: str
    name: str


class BacktestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    metrics: dict
    ran_at: datetime


class CardSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    topic_id: UUID
    slug: str
    title: str
    card_type: CardType


class CardDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    topic_id: UUID
    slug: str
    title: str
    body_md: str
    card_type: CardType
    structured: dict
    strategy_id: UUID | None
    created_at: datetime
    updated_at: datetime
    linked_articles: list[ArticleOut] = []
    backtests: list[BacktestOut] = []
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/web/test_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/schemas.py tests/web/test_service.py
git commit -m "feat(web): pydantic schemas for console API"
```

---

### Task 8: Service layer — slugify, validation, card-detail assembly

**Files:**
- Create: `src/step2quant/web/service.py`
- Test: `tests/web/test_service.py` (append)

- [ ] **Step 1: Write the failing test**

Append to `tests/web/test_service.py`:

```python
import pytest

from step2quant.core.models import Article, Source, Strategy, Backtest
from step2quant.web import service
from step2quant.web.errors import ConflictError, NotFoundError


def test_slugify_ascii_and_cjk():
    assert service.slugify("Moving Average 200") == "moving-average-200"
    # non-ascii falls back to a stable hash-based slug, never empty
    s = service.slugify("期权希腊字母")
    assert s and all(ch.isalnum() or ch == "-" for ch in s)


def test_create_card_derives_slug_and_assembles_detail(session):
    from step2quant.web import repository as repo
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()

    from step2quant.web.schemas import CardCreate
    card = service.create_card(session, CardCreate(topic_id=t.id, title="Hello World", body_md="b"))
    session.flush()
    assert card.slug == "hello-world"

    detail = service.get_card_detail(session, card.id)
    assert detail.title == "Hello World"
    assert detail.linked_articles == []
    assert detail.backtests == []


def test_create_card_duplicate_slug_raises_conflict(session):
    from step2quant.web import repository as repo
    from step2quant.web.schemas import CardCreate
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    service.create_card(session, CardCreate(topic_id=t.id, title="Dup", body_md="b"))
    session.flush()
    with pytest.raises(ConflictError):
        service.create_card(session, CardCreate(topic_id=t.id, title="Dup", body_md="c"))


def test_get_card_detail_missing_raises_notfound(session):
    import uuid
    with pytest.raises(NotFoundError):
        service.get_card_detail(session, uuid.uuid4())


def test_card_detail_includes_backtests_for_linked_strategy(session):
    from step2quant.web import repository as repo
    from step2quant.web.schemas import CardCreate
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    strat = Strategy(name="MA", spec={})
    session.add(strat)
    session.flush()
    session.add(Backtest(strategy_id=strat.id, metrics={"sharpe": 1.2}))
    session.flush()
    card = service.create_card(session, CardCreate(topic_id=t.id, title="C", body_md="b", card_type="strategy"))
    session.flush()
    service.set_card_strategy(session, card.id, strat.id)
    session.flush()
    detail = service.get_card_detail(session, card.id)
    assert detail.backtests[0].metrics == {"sharpe": 1.2}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'step2quant.web.errors'`

- [ ] **Step 3: Create errors module**

Create `src/step2quant/web/errors.py`:

```python
"""Domain errors mapped to HTTP status codes in api.py."""


class NotFoundError(Exception):
    """Requested entity does not exist (-> HTTP 404)."""


class ConflictError(Exception):
    """Uniqueness / integrity conflict (-> HTTP 409)."""
```

- [ ] **Step 4: Create the service**

Create `src/step2quant/web/service.py`:

```python
"""Business logic for the web console: slug derivation, validation, assembly.

Depends only on `core/` and the sibling repository module. Never imports `pipeline/`.
"""
from __future__ import annotations

import hashlib
import re
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import KnowledgeCard, KnowledgeDomain, KnowledgeTopic
from step2quant.web import repository as repo
from step2quant.web.errors import ConflictError, NotFoundError
from step2quant.web.schemas import (
    ArticleOut,
    BacktestOut,
    CardCreate,
    CardDetail,
    CardUpdate,
    DomainCreate,
    TopicCreate,
)

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """ASCII slug; for non-ascii input fall back to a stable short hash so slugs are never empty."""
    lowered = text.strip().lower()
    slug = _SLUG_RE.sub("-", lowered).strip("-")
    if not slug:
        slug = "x-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return slug[:64]


# --- domains ---

def create_domain(s: Session, payload: DomainCreate) -> KnowledgeDomain:
    slug = payload.slug or slugify(payload.name)
    if repo.get_domain_by_slug(s, slug) is not None:
        raise ConflictError(f"domain slug already exists: {slug}")
    return repo.create_domain(
        s, slug=slug, name=payload.name, description=payload.description, sort_order=payload.sort_order
    )


# --- topics ---

def create_topic(s: Session, payload: TopicCreate) -> KnowledgeTopic:
    if repo.get_domain(s, payload.domain_id) is None:
        raise NotFoundError(f"domain not found: {payload.domain_id}")
    slug = payload.slug or slugify(payload.name)
    existing = [t for t in repo.list_topics_for_domain(s, payload.domain_id) if t.slug == slug]
    if existing:
        raise ConflictError(f"topic slug already exists in domain: {slug}")
    return repo.create_topic(
        s,
        domain_id=payload.domain_id,
        slug=slug,
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )


# --- cards ---

def create_card(s: Session, payload: CardCreate) -> KnowledgeCard:
    if payload.topic_id is None or repo.get_topic(s, payload.topic_id) is None:
        raise NotFoundError(f"topic not found: {payload.topic_id}")
    slug = payload.slug or slugify(payload.title)
    existing = [c for c in repo.list_cards_for_topic(s, payload.topic_id) if c.slug == slug]
    if existing:
        raise ConflictError(f"card slug already exists in topic: {slug}")
    return repo.create_card(
        s,
        topic_id=payload.topic_id,
        slug=slug,
        title=payload.title,
        body_md=payload.body_md,
        card_type=payload.card_type,
        structured=payload.structured,
        sort_order=payload.sort_order,
    )


def update_card(s: Session, card_id: UUID, payload: CardUpdate) -> KnowledgeCard:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(card, key, value)
    return card


def set_card_strategy(s: Session, card_id: UUID, strategy_id: UUID | None) -> None:
    if repo.get_card(s, card_id) is None:
        raise NotFoundError(f"card not found: {card_id}")
    repo.set_card_strategy(s, card_id, strategy_id)


def add_article_link(s: Session, card_id: UUID, article_id: UUID, note: str | None) -> None:
    if repo.get_card(s, card_id) is None:
        raise NotFoundError(f"card not found: {card_id}")
    if repo.get_article(s, article_id) is None:
        raise NotFoundError(f"article not found: {article_id}")
    repo.add_article_link(s, card_id=card_id, article_id=article_id, note=note)


def get_card_detail(s: Session, card_id: UUID) -> CardDetail:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    articles = [ArticleOut.model_validate(a) for a in repo.list_article_links(s, card_id)]
    backtests: list[BacktestOut] = []
    if card.strategy_id is not None:
        backtests = [
            BacktestOut.model_validate(b) for b in repo.list_backtests_for_strategy(s, card.strategy_id)
        ]
    detail = CardDetail.model_validate(card)
    detail.linked_articles = articles
    detail.backtests = backtests
    return detail
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/web/test_service.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/web/service.py src/step2quant/web/errors.py tests/web/test_service.py
git commit -m "feat(web): service layer (slugify, validation, card-detail assembly)"
```

---

## Phase 5 — FastAPI app & routers

### Task 9: App factory, DB dependency, knowledge router

**Files:**
- Create: `src/step2quant/web/api.py`
- Test: `tests/web/test_knowledge_api.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_knowledge_api.py`:

```python
def _make_domain(client, name="基础知识"):
    r = client.post("/api/domains", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def _make_topic(client, domain_id, name="趋势跟踪"):
    r = client.post("/api/topics", json={"domain_id": domain_id, "name": name})
    assert r.status_code == 201, r.text
    return r.json()


def test_domain_topic_card_happy_path(client):
    d = _make_domain(client)
    assert d["slug"] == "x-" + d["slug"].split("-", 1)[1] or d["slug"]  # slug non-empty
    listed = client.get("/api/domains").json()
    assert any(x["id"] == d["id"] for x in listed)

    t = _make_topic(client, d["id"])
    topics = client.get(f"/api/domains/{d['slug']}/topics").json()
    assert [x["id"] for x in topics] == [t["id"]]

    r = client.post("/api/cards", json={"topic_id": t["id"], "title": "Moving Average", "body_md": "ma"})
    assert r.status_code == 201, r.text
    card = r.json()
    assert card["slug"] == "moving-average"

    cards = client.get(f"/api/topics/{t['id']}/cards").json()
    assert [c["id"] for c in cards] == [card["id"]]

    detail = client.get(f"/api/cards/{card['id']}").json()
    assert detail["title"] == "Moving Average"
    assert detail["linked_articles"] == []


def test_duplicate_card_slug_returns_409(client):
    d = _make_domain(client, name="经典策略")
    t = _make_topic(client, d["id"])
    client.post("/api/cards", json={"topic_id": t["id"], "title": "Dup", "body_md": "a"})
    r = client.post("/api/cards", json={"topic_id": t["id"], "title": "Dup", "body_md": "b"})
    assert r.status_code == 409


def test_card_for_missing_topic_returns_404(client):
    import uuid
    r = client.post("/api/cards", json={"topic_id": str(uuid.uuid4()), "title": "X", "body_md": "b"})
    assert r.status_code == 404


def test_get_missing_card_returns_404(client):
    import uuid
    r = client.get(f"/api/cards/{uuid.uuid4()}")
    assert r.status_code == 404


def test_invalid_card_payload_returns_422(client):
    r = client.post("/api/cards", json={"title": "", "body_md": "b"})
    assert r.status_code == 422
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_knowledge_api.py -v`
Expected: FAIL with `ImportError: cannot import name 'create_app'`

- [ ] **Step 3: Create the API with the knowledge router**

Create `src/step2quant/web/api.py`:

```python
"""FastAPI app for the web console. Depends on core/ only; never imports pipeline/."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.web import repository as repo
from step2quant.web import service
from step2quant.web.errors import ConflictError, NotFoundError
from step2quant.web.schemas import (
    ArticleLinkCreate,
    ArticleOut,
    CardCreate,
    CardDetail,
    CardSummary,
    CardUpdate,
    DomainCreate,
    DomainOut,
    SourceOut,
    StrategyLink,
    TopicCreate,
    TopicOut,
)

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine_from_url(load_settings().db_url)
    return _engine


def get_session() -> Iterator[Session]:
    s = Session(_get_engine())
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


knowledge = APIRouter(prefix="/api", tags=["knowledge"])


@knowledge.get("/domains", response_model=list[DomainOut])
def list_domains(s: Session = Depends(get_session)):
    return repo.list_domains(s)


@knowledge.post("/domains", response_model=DomainOut, status_code=201)
def create_domain(payload: DomainCreate, s: Session = Depends(get_session)):
    return service.create_domain(s, payload)


@knowledge.delete("/domains/{domain_id}", status_code=204)
def delete_domain(domain_id: UUID, s: Session = Depends(get_session)):
    repo.delete_domain(s, domain_id)


@knowledge.get("/domains/{slug}/topics", response_model=list[TopicOut])
def topics_for_domain(slug: str, s: Session = Depends(get_session)):
    domain = repo.get_domain_by_slug(s, slug)
    if domain is None:
        raise HTTPException(status_code=404, detail="domain not found")
    return repo.list_topics_for_domain(s, domain.id)


@knowledge.post("/topics", response_model=TopicOut, status_code=201)
def create_topic(payload: TopicCreate, s: Session = Depends(get_session)):
    return service.create_topic(s, payload)


@knowledge.delete("/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: UUID, s: Session = Depends(get_session)):
    repo.delete_topic(s, topic_id)


@knowledge.get("/topics/{topic_id}/cards", response_model=list[CardSummary])
def cards_for_topic(topic_id: UUID, s: Session = Depends(get_session)):
    return repo.list_cards_for_topic(s, topic_id)


@knowledge.post("/cards", response_model=CardDetail, status_code=201)
def create_card(payload: CardCreate, s: Session = Depends(get_session)):
    card = service.create_card(s, payload)
    s.flush()
    return service.get_card_detail(s, card.id)


@knowledge.get("/cards/{card_id}", response_model=CardDetail)
def get_card(card_id: UUID, s: Session = Depends(get_session)):
    return service.get_card_detail(s, card_id)


@knowledge.patch("/cards/{card_id}", response_model=CardDetail)
def update_card(card_id: UUID, payload: CardUpdate, s: Session = Depends(get_session)):
    service.update_card(s, card_id, payload)
    s.flush()
    return service.get_card_detail(s, card_id)


@knowledge.delete("/cards/{card_id}", status_code=204)
def delete_card(card_id: UUID, s: Session = Depends(get_session)):
    repo.delete_card(s, card_id)


@knowledge.post("/cards/{card_id}/articles", status_code=204)
def link_article(card_id: UUID, payload: ArticleLinkCreate, s: Session = Depends(get_session)):
    service.add_article_link(s, card_id, payload.article_id, payload.note)


@knowledge.delete("/cards/{card_id}/articles/{article_id}", status_code=204)
def unlink_article(card_id: UUID, article_id: UUID, s: Session = Depends(get_session)):
    repo.remove_article_link(s, card_id=card_id, article_id=article_id)


@knowledge.put("/cards/{card_id}/strategy", response_model=CardDetail)
def set_strategy(card_id: UUID, payload: StrategyLink, s: Session = Depends(get_session)):
    service.set_card_strategy(s, card_id, payload.strategy_id)
    s.flush()
    return service.get_card_detail(s, card_id)


@knowledge.get("/search", response_model=list[CardSummary])
def search(q: str = Query(min_length=1), s: Session = Depends(get_session)):
    return repo.search_cards(s, q)


def create_app() -> FastAPI:
    app = FastAPI(title="step2Quant Console")

    @app.exception_handler(NotFoundError)
    def _notfound(_request, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    def _conflict(_request, exc: ConflictError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(IntegrityError)
    def _integrity(_request, exc: IntegrityError):
        return JSONResponse(status_code=409, content={"detail": "integrity conflict"})

    app.include_router(knowledge)

    # Serve the built SPA when present (prod). Mounted last so /api takes priority.
    dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")

    return app


app = create_app()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/web/test_knowledge_api.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/api.py tests/web/test_knowledge_api.py
git commit -m "feat(web): FastAPI app factory + knowledge router"
```

---

### Task 10: Feed router

**Files:**
- Modify: `src/step2quant/web/api.py`
- Test: `tests/web/test_feed_api.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_feed_api.py`:

```python
from datetime import UTC, datetime

from step2quant.core.models import Article, Source


def _seed(session):
    src = Source(slug="ssrn", name="SSRN", adapter="ssrn")
    session.add(src)
    session.flush()
    session.add(Article(source_id=src.id, external_id="1", url="http://1", title="Alpha paper",
                        published_at=datetime(2026, 6, 4, 9, tzinfo=UTC)))
    session.add(Article(source_id=src.id, external_id="2", url="http://2", title="Beta paper",
                        published_at=datetime(2026, 6, 3, 9, tzinfo=UTC)))
    session.commit()


def test_feed_lists_and_filters(client, session):
    _seed(session)
    all_rows = client.get("/api/feed/articles").json()
    assert {a["title"] for a in all_rows} == {"Alpha paper", "Beta paper"}

    day = client.get("/api/feed/articles", params={"date": "2026-06-04"}).json()
    assert [a["title"] for a in day] == ["Alpha paper"]

    by_q = client.get("/api/feed/articles", params={"q": "beta"}).json()
    assert [a["title"] for a in by_q] == ["Beta paper"]

    by_src = client.get("/api/feed/articles", params={"source": "ssrn"}).json()
    assert len(by_src) == 2

    sources = client.get("/api/feed/sources").json()
    assert [s["slug"] for s in sources] == ["ssrn"]


def test_feed_article_detail_404(client):
    import uuid
    assert client.get(f"/api/feed/articles/{uuid.uuid4()}").status_code == 404
```

Note: `client` and `session` share the same `engine` fixture, so rows seeded via `session` are visible to `client`.

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/web/test_feed_api.py -v`
Expected: FAIL with `404` / `assert` errors (feed routes don't exist yet)

- [ ] **Step 3: Add the feed router**

In `src/step2quant/web/api.py`, add after the `knowledge` router definitions (before `def create_app`):

```python
feed = APIRouter(prefix="/api/feed", tags=["feed"])


@feed.get("/sources", response_model=list[SourceOut])
def feed_sources(s: Session = Depends(get_session)):
    return repo.list_sources(s)


@feed.get("/articles", response_model=list[ArticleOut])
def feed_articles(
    date: date | None = None,
    source: str | None = None,
    q: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    s: Session = Depends(get_session),
):
    return repo.list_articles(s, on_date=date, source_slug=source, q=q, limit=limit, offset=offset)


@feed.get("/articles/{article_id}", response_model=ArticleOut)
def feed_article(article_id: UUID, s: Session = Depends(get_session)):
    article = repo.get_article(s, article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="article not found")
    return article
```

Then in `create_app`, add `app.include_router(feed)` immediately after `app.include_router(knowledge)`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/web/ -v`
Expected: PASS (whole web suite)

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/api.py tests/web/test_feed_api.py
git commit -m "feat(web): read-only daily feed router"
```

---

### Task 11: uvicorn entrypoint

**Files:**
- Create: `src/step2quant/web/__main__.py`

- [ ] **Step 1: Create the entrypoint**

Create `src/step2quant/web/__main__.py`:

```python
"""Run the console: `python -m step2quant.web` (or the `step2quant-web` script)."""
from __future__ import annotations

import os


def main() -> None:
    import uvicorn

    host = os.environ.get("STEP2QUANT_WEB_HOST", "127.0.0.1")
    port = int(os.environ.get("STEP2QUANT_WEB_PORT", "8000"))
    uvicorn.run("step2quant.web.api:app", host=host, port=port, factory=False)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify the app imports and starts (smoke)**

Run:
```bash
uv run python -c "from step2quant.web.api import app; print(type(app).__name__)"
```
Expected: prints `FastAPI`, exit 0.

- [ ] **Step 3: Commit**

```bash
git add src/step2quant/web/__main__.py
git commit -m "feat(web): uvicorn entrypoint (python -m step2quant.web)"
```

---

## Phase 6 — Frontend (Vue 3 + Vite)

> Frontend tests are intentionally minimal per the spec (single smoke test). Each task below
> creates complete files. Run `npm install` once in Task 12 before later tasks.

### Task 12: Frontend scaffold

**Files:**
- Create: `frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`
- Create: `frontend/src/main.js`, `frontend/src/api.js`, `frontend/src/App.vue`

- [ ] **Step 1: Create `frontend/package.json`**

```json
{
  "name": "step2quant-console",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest run"
  },
  "dependencies": {
    "markdown-it": "^14.1.0",
    "vue": "^3.4.0",
    "vue-router": "^4.3.0"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^5.0.0",
    "jsdom": "^24.0.0",
    "vite": "^5.2.0",
    "vitest": "^1.6.0"
  }
}
```

- [ ] **Step 2: Create `frontend/vite.config.js`**

```javascript
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  build: { outDir: 'dist' },
  test: { environment: 'jsdom' },
})
```

- [ ] **Step 3: Create `frontend/index.html`**

```html
<!doctype html>
<html lang="zh">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>step2Quant 控制台</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
```

- [ ] **Step 4: Create `frontend/src/api.js`**

```javascript
// Thin fetch wrapper. All paths are relative so the Vite dev proxy / prod StaticFiles both work.
async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    let detail = res.statusText
    try { detail = (await res.json()).detail } catch { /* ignore */ }
    throw new Error(`${res.status}: ${detail}`)
  }
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  listDomains: () => request('/domains'),
  createDomain: (body) => request('/domains', { method: 'POST', body: JSON.stringify(body) }),
  topicsForDomain: (slug) => request(`/domains/${slug}/topics`),
  createTopic: (body) => request('/topics', { method: 'POST', body: JSON.stringify(body) }),
  cardsForTopic: (topicId) => request(`/topics/${topicId}/cards`),
  createCard: (body) => request('/cards', { method: 'POST', body: JSON.stringify(body) }),
  getCard: (id) => request(`/cards/${id}`),
  updateCard: (id, body) => request(`/cards/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteCard: (id) => request(`/cards/${id}`, { method: 'DELETE' }),
  linkArticle: (id, body) => request(`/cards/${id}/articles`, { method: 'POST', body: JSON.stringify(body) }),
  unlinkArticle: (id, articleId) => request(`/cards/${id}/articles/${articleId}`, { method: 'DELETE' }),
  setStrategy: (id, body) => request(`/cards/${id}/strategy`, { method: 'PUT', body: JSON.stringify(body) }),
  search: (q) => request(`/search?q=${encodeURIComponent(q)}`),
  feedArticles: (params) => request(`/feed/articles?${new URLSearchParams(params)}`),
  feedSources: () => request('/feed/sources'),
}
```

- [ ] **Step 5: Create `frontend/src/App.vue`**

```vue
<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="layout">
    <header class="topbar">
      <strong>step2Quant 控制台</strong>
      <nav>
        <RouterLink to="/">知识库</RouterLink>
        <RouterLink to="/feed">每日动态</RouterLink>
      </nav>
    </header>
    <main><RouterView /></main>
  </div>
</template>

<style>
body { margin: 0; font-family: system-ui, sans-serif; color: #1a1a1a; }
.topbar { display: flex; gap: 24px; align-items: center; padding: 12px 20px; border-bottom: 1px solid #e5e5e5; }
.topbar nav a { margin-right: 16px; text-decoration: none; color: #2563eb; }
.topbar nav a.router-link-active { font-weight: 600; }
main { padding: 20px; }
</style>
```

- [ ] **Step 6: Create `frontend/src/main.js`**

```javascript
import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'

createApp(App).use(router).mount('#app')
```

- [ ] **Step 7: Install dependencies**

Run (from repo root):
```bash
cd frontend && npm install && cd ..
```
Expected: `node_modules/` created, exit 0. (The router import resolves in Task 13.)

- [ ] **Step 8: Add frontend build artifacts to .gitignore**

Append to `.gitignore`:
```
frontend/node_modules/
frontend/dist/
```

- [ ] **Step 9: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/vite.config.js frontend/index.html frontend/src/api.js frontend/src/App.vue frontend/src/main.js .gitignore
git commit -m "feat(frontend): Vite + Vue scaffold, API client, app shell"
```

---

### Task 13: Router + knowledge views

**Files:**
- Create: `frontend/src/router.js`
- Create: `frontend/src/components/DomainTree.vue`
- Create: `frontend/src/views/{KnowledgeHome,TopicCards,CardDetail,CardEditor}.vue`

- [ ] **Step 1: Create `frontend/src/router.js`**

```javascript
import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: () => import('./views/KnowledgeHome.vue') },
    { path: '/topics/:topicId', name: 'topic', component: () => import('./views/TopicCards.vue'), props: true },
    { path: '/cards/new', name: 'card-new', component: () => import('./views/CardEditor.vue') },
    { path: '/cards/:id', name: 'card', component: () => import('./views/CardDetail.vue'), props: true },
    { path: '/cards/:id/edit', name: 'card-edit', component: () => import('./views/CardEditor.vue'), props: true },
    { path: '/feed', name: 'feed', component: () => import('./views/FeedList.vue') },
  ],
})
```

- [ ] **Step 2: Create `frontend/src/components/DomainTree.vue`**

```vue
<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'

const router = useRouter()
const domains = ref([])
const topicsByDomain = ref({})

async function load() {
  domains.value = await api.listDomains()
  for (const d of domains.value) {
    topicsByDomain.value[d.id] = await api.topicsForDomain(d.slug)
  }
}
onMounted(load)
</script>

<template>
  <aside class="tree">
    <div v-for="d in domains" :key="d.id" class="domain">
      <div class="domain-name">{{ d.name }}</div>
      <ul>
        <li v-for="t in (topicsByDomain[d.id] || [])" :key="t.id">
          <a href="#" @click.prevent="router.push({ name: 'topic', params: { topicId: t.id } })">{{ t.name }}</a>
        </li>
      </ul>
    </div>
  </aside>
</template>

<style scoped>
.tree { width: 220px; border-right: 1px solid #eee; padding-right: 12px; }
.domain-name { font-weight: 600; margin: 10px 0 4px; }
.tree ul { list-style: none; padding-left: 12px; margin: 0; }
.tree a { color: #2563eb; text-decoration: none; }
</style>
```

- [ ] **Step 3: Create `frontend/src/views/KnowledgeHome.vue`**

```vue
<script setup>
import DomainTree from '@/components/DomainTree.vue'
</script>

<template>
  <div class="home">
    <DomainTree />
    <section class="hint">
      <h2>知识库</h2>
      <p>从左侧选择一个主题查看卡片,或 <RouterLink to="/cards/new">新建卡片</RouterLink>。</p>
    </section>
  </div>
</template>

<style scoped>
.home { display: flex; gap: 20px; }
.hint { color: #555; }
</style>
```

- [ ] **Step 4: Create `frontend/src/views/TopicCards.vue`**

```vue
<script setup>
import { onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ topicId: { type: String, required: true } })
const cards = ref([])

async function load() { cards.value = await api.cardsForTopic(props.topicId) }
onMounted(load)
watch(() => props.topicId, load)
</script>

<template>
  <div>
    <h2>卡片列表</h2>
    <RouterLink :to="`/cards/new?topic=${topicId}`">+ 新建卡片</RouterLink>
    <ul>
      <li v-for="c in cards" :key="c.id">
        <RouterLink :to="`/cards/${c.id}`">{{ c.title }}</RouterLink>
        <span class="badge">{{ c.card_type }}</span>
      </li>
    </ul>
    <p v-if="cards.length === 0">该主题暂无卡片。</p>
  </div>
</template>

<style scoped>
.badge { margin-left: 8px; font-size: 12px; color: #888; }
</style>
```

- [ ] **Step 5: Create `frontend/src/views/CardDetail.vue`**

```vue
<script setup>
import MarkdownIt from 'markdown-it'
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ id: { type: String, required: true } })
const md = new MarkdownIt()
const card = ref(null)

async function load() { card.value = await api.getCard(props.id) }
onMounted(load)
watch(() => props.id, load)

const renderedBody = computed(() => (card.value ? md.render(card.value.body_md) : ''))
</script>

<template>
  <div v-if="card">
    <h2>{{ card.title }} <span class="badge">{{ card.card_type }}</span></h2>
    <RouterLink :to="`/cards/${card.id}/edit`">编辑</RouterLink>
    <article class="body" v-html="renderedBody"></article>

    <section v-if="card.card_type === 'strategy' && Object.keys(card.structured).length">
      <h3>策略结构化字段</h3>
      <table>
        <tr v-for="(v, k) in card.structured" :key="k"><th>{{ k }}</th><td>{{ v }}</td></tr>
      </table>
    </section>

    <section v-if="card.linked_articles.length">
      <h3>关联文章</h3>
      <ul>
        <li v-for="a in card.linked_articles" :key="a.id">
          <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
        </li>
      </ul>
    </section>

    <section v-if="card.backtests.length">
      <h3>回测结果(只读)</h3>
      <ul>
        <li v-for="b in card.backtests" :key="b.id">{{ b.ran_at }} — {{ JSON.stringify(b.metrics) }}</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.badge { font-size: 13px; color: #888; }
.body { margin-top: 12px; line-height: 1.6; }
table { border-collapse: collapse; }
th, td { border: 1px solid #eee; padding: 4px 10px; text-align: left; }
</style>
```

- [ ] **Step 6: Create `frontend/src/views/CardEditor.vue`**

```vue
<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api'

const props = defineProps({ id: { type: String, default: null } })
const route = useRoute()
const router = useRouter()

const form = ref({
  topic_id: route.query.topic || '',
  title: '',
  body_md: '',
  card_type: 'basic',
  structured: {},
})
const structuredText = ref('{}')
const error = ref('')

onMounted(async () => {
  if (props.id) {
    const c = await api.getCard(props.id)
    form.value = { topic_id: c.topic_id, title: c.title, body_md: c.body_md, card_type: c.card_type, structured: c.structured }
    structuredText.value = JSON.stringify(c.structured, null, 2)
  }
})

async function save() {
  error.value = ''
  try {
    form.value.structured = JSON.parse(structuredText.value || '{}')
  } catch {
    error.value = 'structured 不是合法 JSON'
    return
  }
  try {
    if (props.id) {
      await api.updateCard(props.id, {
        title: form.value.title, body_md: form.value.body_md,
        card_type: form.value.card_type, structured: form.value.structured,
      })
      router.push(`/cards/${props.id}`)
    } else {
      const created = await api.createCard(form.value)
      router.push(`/cards/${created.id}`)
    }
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <div class="editor">
    <h2>{{ id ? '编辑卡片' : '新建卡片' }}</h2>
    <p v-if="error" class="err">{{ error }}</p>
    <label>主题 ID<input v-model="form.topic_id" :disabled="!!id" /></label>
    <label>标题<input v-model="form.title" /></label>
    <label>类型
      <select v-model="form.card_type"><option value="basic">basic</option><option value="strategy">strategy</option></select>
    </label>
    <label>正文 (Markdown)<textarea v-model="form.body_md" rows="12"></textarea></label>
    <label v-if="form.card_type === 'strategy'">结构化字段 (JSON)<textarea v-model="structuredText" rows="6"></textarea></label>
    <button @click="save">保存</button>
  </div>
</template>

<style scoped>
.editor { max-width: 720px; display: flex; flex-direction: column; gap: 10px; }
label { display: flex; flex-direction: column; font-size: 14px; gap: 4px; }
input, textarea, select { font: inherit; padding: 6px; }
.err { color: #b91c1c; }
button { align-self: flex-start; padding: 8px 18px; }
</style>
```

- [ ] **Step 7: Verify the build compiles**

Run:
```bash
cd frontend && npm run build && cd ..
```
Expected: `dist/` produced, exit 0, no Vue compile errors.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/router.js frontend/src/components/DomainTree.vue frontend/src/views/KnowledgeHome.vue frontend/src/views/TopicCards.vue frontend/src/views/CardDetail.vue frontend/src/views/CardEditor.vue
git commit -m "feat(frontend): router + knowledge views (tree, list, detail, editor)"
```

---

### Task 14: Daily feed view + article-link bridge

**Files:**
- Create: `frontend/src/views/FeedList.vue`
- Create: `frontend/src/components/ArticleLinkPicker.vue`

- [ ] **Step 1: Create `frontend/src/components/ArticleLinkPicker.vue`**

```vue
<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/api'

const props = defineProps({ article: { type: Object, required: true } })
const emit = defineEmits(['linked'])

const cards = ref([])
const selectedCard = ref('')
const message = ref('')

onMounted(async () => {
  // Offer existing cards to attach to (search empty-string-safe: use a broad query).
  cards.value = await api.search(props.article.title.slice(0, 3) || 'a').catch(() => [])
})

async function attach() {
  if (!selectedCard.value) return
  try {
    await api.linkArticle(selectedCard.value, { article_id: props.article.id, note: null })
    message.value = '已关联'
    emit('linked', { cardId: selectedCard.value, articleId: props.article.id })
  } catch (e) {
    message.value = e.message
  }
}
</script>

<template>
  <span class="picker">
    <select v-model="selectedCard">
      <option value="">关联到卡片…</option>
      <option v-for="c in cards" :key="c.id" :value="c.id">{{ c.title }}</option>
    </select>
    <button :disabled="!selectedCard" @click="attach">关联</button>
    <RouterLink :to="`/cards/new`">引用此文新建</RouterLink>
    <span v-if="message" class="msg">{{ message }}</span>
  </span>
</template>

<style scoped>
.picker { display: inline-flex; gap: 6px; align-items: center; }
.msg { color: #16a34a; font-size: 12px; }
</style>
```

- [ ] **Step 2: Create `frontend/src/views/FeedList.vue`**

```vue
<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/api'
import ArticleLinkPicker from '@/components/ArticleLinkPicker.vue'

const articles = ref([])
const sources = ref([])
const filters = ref({ date: '', source: '', q: '' })

async function load() {
  const params = {}
  if (filters.value.date) params.date = filters.value.date
  if (filters.value.source) params.source = filters.value.source
  if (filters.value.q) params.q = filters.value.q
  articles.value = await api.feedArticles(params)
}

onMounted(async () => {
  sources.value = await api.feedSources()
  await load()
})
</script>

<template>
  <div>
    <h2>每日动态</h2>
    <div class="filters">
      <input type="date" v-model="filters.date" @change="load" />
      <select v-model="filters.source" @change="load">
        <option value="">全部来源</option>
        <option v-for="s in sources" :key="s.id" :value="s.slug">{{ s.name }}</option>
      </select>
      <input v-model="filters.q" placeholder="关键词" @keyup.enter="load" />
      <button @click="load">筛选</button>
    </div>
    <ul class="feed">
      <li v-for="a in articles" :key="a.id">
        <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
        <span class="meta">{{ a.published_at }}</span>
        <span v-if="a.digest_sent_at" class="sent">已推送</span>
        <ArticleLinkPicker :article="a" />
      </li>
    </ul>
    <p v-if="articles.length === 0">没有匹配的文章。</p>
  </div>
</template>

<style scoped>
.filters { display: flex; gap: 8px; margin-bottom: 12px; }
.feed { list-style: none; padding: 0; }
.feed li { padding: 8px 0; border-bottom: 1px solid #f0f0f0; display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.meta { color: #999; font-size: 12px; }
.sent { color: #16a34a; font-size: 12px; }
</style>
```

- [ ] **Step 3: Verify the build compiles**

Run:
```bash
cd frontend && npm run build && cd ..
```
Expected: `dist/` produced, exit 0.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/views/FeedList.vue frontend/src/components/ArticleLinkPicker.vue
git commit -m "feat(frontend): daily feed view + article-to-card link bridge"
```

---

### Task 15: Frontend smoke test

**Files:**
- Create: `frontend/src/__tests__/smoke.test.js`

- [ ] **Step 1: Write the smoke test**

Create `frontend/src/__tests__/smoke.test.js`:

```javascript
import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import App from '../App.vue'
import { router } from '../router'

vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve([]) })))

describe('App', () => {
  it('mounts and shows the title', async () => {
    router.push('/')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [router] } })
    expect(wrapper.text()).toContain('step2Quant 控制台')
  })
})
```

- [ ] **Step 2: Add the test-utils dev dependency**

In `frontend/package.json` `devDependencies`, add:
```json
    "@vue/test-utils": "^2.4.0",
```
Then run: `cd frontend && npm install && cd ..`

- [ ] **Step 3: Run the smoke test**

Run: `cd frontend && npm test && cd ..`
Expected: 1 passed.

- [ ] **Step 4: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/__tests__/smoke.test.js
git commit -m "test(frontend): App mount smoke test"
```

---

## Phase 7 — Documentation

### Task 16: Write CLAUDE.md (project tour + coupling rules + codegraph workflow)

**Files:**
- Create: `CLAUDE.md`

- [ ] **Step 1: Create `CLAUDE.md`**

```markdown
# CLAUDE.md — step2Quant

Personal pipeline: trading ideas → executable strategies. Postgres-backed, Python 3.12, `uv`.

## Architecture map

- `src/step2quant/core/` — shared building blocks: `models.py` (all SQLAlchemy models),
  `db.py` (engine + `session_scope`), `config.py` (`load_settings`), `logging.py`, `source_loader.py`.
- `src/step2quant/pipeline/` — batch jobs (`collector`, `notifier`). **Pipeline modules never import
  each other**; they communicate only through Postgres columns on `articles`.
- `src/step2quant/adapters/`, `fetching/` — source adapters and HTTP/browser fetchers.
- `src/step2quant/web/` — interactive console (FastAPI JSON API + Vue SPA). Routers: `knowledge`
  (CRUD) and `feed` (read-only over `articles`/`sources`).
- `frontend/` — Vue 3 + Vite SPA, built to `frontend/dist/` and served by FastAPI in production.

## Coupling rules (must hold)

- `pipeline/*.py` must not import each other. Shared code lives in `core/`.
- The web layer (`web/`) imports `core/` only — never `pipeline/`, and vice versa.
- The web layer reads `articles`/`sources` **read-only** and must never write pipeline-owned state
  columns (`digest_sent_at`, `ai_processed_at`, `articles.strategy_id`, etc.). Its only writes are
  to the `knowledge_*` tables and `card_article_links`.

## Commands

- Tests: `uv run pytest` · web suite: `uv run pytest tests/web/`
- Run console: `uv run python -m step2quant.web` (env `STEP2QUANT_WEB_HOST` / `STEP2QUANT_WEB_PORT`)
- Frontend dev: `cd frontend && npm run dev` · build: `npm run build`
- Migrations: `uv run alembic upgrade head`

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
```

- [ ] **Step 2: Verify codegraph commands referenced actually exist**

Run: `codegraph --help`
Expected: output lists `sync`, `query`, `callers`, `callees`, `impact`, `context`, `affected` — confirming the table is accurate.

- [ ] **Step 3: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: CLAUDE.md with architecture map, coupling rules, codegraph workflow"
```

---

## Phase 8 — Final verification

### Task 17: Full test sweep + README pointer

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run the full backend suite**

Run: `uv run pytest -q`
Expected: all tests pass (existing + new `tests/web/`).

- [ ] **Step 2: Run lint**

Run: `uv run ruff check src/step2quant/web tests/web`
Expected: no errors (fix any reported).

- [ ] **Step 3: Run the frontend build + smoke test**

Run: `cd frontend && npm run build && npm test && cd ..`
Expected: build succeeds, 1 test passes.

- [ ] **Step 4: Add a console section to README.md**

Append to `README.md` (after the "Tests" section):

```markdown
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

Knowledge taxonomy is three levels: domain → topic → card. Cards carry Markdown bodies plus optional
structured JSON (for strategy cards), can cite collected articles, and can link to a `strategies` row
to display its backtests read-only.
```

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: README web console section"
```

---

## Self-Review notes (for the implementer)

- **Spec coverage:** three-level taxonomy (Task 1–2), unified Markdown + JSONB card model (Task 1, 7),
  card↔article links (Task 6, 9), card↔strategy + read-only backtests (Task 6, 8, 9), FastAPI
  knowledge+feed routers (Task 9–10), single-process static serving (Task 9), Vue views incl. daily
  feed + link bridge (Task 13–14), CLAUDE.md codegraph workflow (Task 16). All spec sections map to a
  task.
- **Type consistency:** repository function names (`create_card`, `list_cards_for_topic`,
  `add_article_link`, `set_card_strategy`, `list_backtests_for_strategy`, `list_articles`) are used
  identically across service/api/tests. Schema names (`CardCreate`, `CardDetail`, `CardSummary`,
  `ArticleOut`, `BacktestOut`) match between schemas.py, service.py, and api.py.
- **Placeholder scan:** no TBD/TODO/"add error handling"-style steps; every code step ships complete
  code and every command step states expected output.
```

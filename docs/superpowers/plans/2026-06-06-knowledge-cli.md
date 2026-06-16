# Knowledge CLI + Dynamic Card Types Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a complete `step2quant-knowledge` CLI (taxonomy management, single-add, Markdown-tree batch import) backed by a shared `knowledge/` package, and make `card_type` a dynamic lookup table instead of a Postgres enum.

**Architecture:** Knowledge authoring logic moves out of `web/` into a new `src/step2quant/knowledge/` package (repository + service + errors, `core/`-only). The web `knowledge` router and the new CLI are thin adapters over it. `card_type` becomes a `String` validated against a new `knowledge_card_types` table.

**Tech Stack:** Python 3.12, SQLAlchemy 2, Alembic, Click, pyyaml (all already deps), pytest + pytest-postgresql, Vue 3.

**Branch:** `knowledge-cli` (already checked out; the spec is committed there).

**Spec:** `docs/superpowers/specs/2026-06-06-knowledge-cli-design.md`

**Sequencing note:** Task 1 is a **pure move** (no behavior change — `card_type` stays an enum, no validation/upserts added). The dynamic-type model, validation, upsert helpers, and all test/fixture seeding land together in **Task 2**, so the suite stays green at every task boundary.

---

## File structure (end state)

```
src/step2quant/knowledge/
  __init__.py
  errors.py        # moved from web/errors.py + ValidationError
  repository.py    # knowledge tables + card_types + get_article + list_backtests_for_strategy
  service.py       # slugify, create_*/upsert_*, card-type CRUD + validation (plain params)
  cli.py           # Click group: import/export/card/domain/topic/type
src/step2quant/web/
  repository.py    # feed-only: list_sources, list_articles
  api.py           # imports knowledge.repository + knowledge.service; builds CardDetail locally
  schemas.py       # CardType -> str; + CardTypeOut
  (errors.py and service.py removed)
migrations/versions/003_card_types.py
tests/knowledge/
  conftest.py  test_repository.py  test_service.py  test_card_types.py  test_cli.py
```

---

### Task 1: Extract the `knowledge/` package (pure refactor, no behavior change)

`card_type` stays an enum; no validation or upsert logic is added here. This is purely a move + rewire so behavior is identical.

**Files:**
- Create: `src/step2quant/knowledge/__init__.py`, `repository.py`, `service.py`; move `errors.py`
- Modify: `src/step2quant/web/repository.py`, `src/step2quant/web/api.py`
- Delete: `src/step2quant/web/service.py`
- Move tests: `tests/web/test_repository.py` + `tests/web/test_service.py` → `tests/knowledge/`

- [ ] **Step 1: Create the package + move errors**

```bash
mkdir -p src/step2quant/knowledge
touch src/step2quant/knowledge/__init__.py
git mv src/step2quant/web/errors.py src/step2quant/knowledge/errors.py
```

Append a `ValidationError` to `src/step2quant/knowledge/errors.py` (keep `NotFoundError`/`ConflictError`):

```python
class ValidationError(Exception):
    """Bad input that is neither a missing row nor a uniqueness conflict (-> HTTP 400)."""
```

- [ ] **Step 2: Create `knowledge/repository.py`**

Create `src/step2quant/knowledge/repository.py` with the knowledge + cross-read functions (everything from the current `web/repository.py` **except** the feed-only `list_sources`/`list_articles`). Card-type repo functions are NOT added here yet (Task 2).

```python
"""Pure SQLAlchemy queries for the knowledge base. No business logic, no HTTP."""
from __future__ import annotations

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


def create_domain(
    s: Session, *, slug: str, name: str, description: str | None, sort_order: int
) -> KnowledgeDomain:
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


def create_topic(
    s: Session, *, domain_id: UUID, slug: str, name: str, description: str | None, sort_order: int
) -> KnowledgeTopic:
    t = KnowledgeTopic(
        domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order
    )
    s.add(t)
    return t


def delete_topic(s: Session, topic_id: UUID) -> None:
    t = s.get(KnowledgeTopic, topic_id)
    if t is not None:
        s.delete(t)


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
    s: Session, *, topic_id: UUID, slug: str, title: str, body_md: str,
    card_type: str, structured: dict, sort_order: int,
) -> KnowledgeCard:
    c = KnowledgeCard(
        topic_id=topic_id, slug=slug, title=title, body_md=body_md,
        card_type=card_type, structured=structured, sort_order=sort_order,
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
            select(Backtest).where(Backtest.strategy_id == strategy_id).order_by(Backtest.ran_at.desc())
        )
    )


# --- shared read (knowledge link validation + feed article detail) ---

def get_article(s: Session, article_id: UUID) -> Article | None:
    return s.get(Article, article_id)
```

- [ ] **Step 3: Trim `web/repository.py` to feed-only**

Replace the entire contents of `src/step2quant/web/repository.py` with:

```python
"""Pure SQLAlchemy queries for the read-only daily feed. No business logic, no HTTP."""
from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from step2quant.core.models import Article, Source


def list_sources(s: Session) -> list[Source]:
    return list(s.scalars(select(Source).order_by(Source.name)))


def list_articles(
    s: Session, *, on_date: date | None, source_slug: str | None, q: str | None,
    limit: int, offset: int,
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

- [ ] **Step 4: Create `knowledge/service.py`** (minimal pure move — validation/upserts arrive in Task 2)

Create `src/step2quant/knowledge/service.py`:

```python
"""Business logic for the knowledge base: slug derivation, validation, assembly.

Depends only on `core/` and the sibling repository module. No web/Pydantic deps.
"""
from __future__ import annotations

import hashlib
import re
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import KnowledgeCard, KnowledgeDomain, KnowledgeTopic
from step2quant.knowledge import repository as repo
from step2quant.knowledge.errors import ConflictError, NotFoundError

# Collapse runs of non-word chars (and underscores) to a hyphen. `\W` is Unicode-aware
# for str patterns, so CJK letters/digits are PRESERVED (Chinese-first knowledge base).
_SLUG_RE = re.compile(r"[\W_]+")


def slugify(text: str) -> str:
    lowered = text.strip().lower()
    slug = _SLUG_RE.sub("-", lowered).strip("-")
    if not slug:
        slug = "x-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return slug[:64].strip("-")


def create_domain(
    s: Session, *, name: str, slug: str | None = None, description: str | None = None,
    sort_order: int = 0,
) -> KnowledgeDomain:
    slug = slug or slugify(name)
    if repo.get_domain_by_slug(s, slug) is not None:
        raise ConflictError(f"domain slug already exists: {slug}")
    return repo.create_domain(s, slug=slug, name=name, description=description, sort_order=sort_order)


def create_topic(
    s: Session, *, domain_id: UUID, name: str, slug: str | None = None,
    description: str | None = None, sort_order: int = 0,
) -> KnowledgeTopic:
    if repo.get_domain(s, domain_id) is None:
        raise NotFoundError(f"domain not found: {domain_id}")
    slug = slug or slugify(name)
    if any(t.slug == slug for t in repo.list_topics_for_domain(s, domain_id)):
        raise ConflictError(f"topic slug already exists in domain: {slug}")
    return repo.create_topic(
        s, domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order
    )


def create_card(
    s: Session, *, topic_id: UUID, title: str, body_md: str, slug: str | None = None,
    card_type: str = "basic", structured: dict | None = None, sort_order: int = 0,
) -> KnowledgeCard:
    if repo.get_topic(s, topic_id) is None:
        raise NotFoundError(f"topic not found: {topic_id}")
    slug = slug or slugify(title)
    if any(c.slug == slug for c in repo.list_cards_for_topic(s, topic_id)):
        raise ConflictError(f"card slug already exists in topic: {slug}")
    return repo.create_card(
        s, topic_id=topic_id, slug=slug, title=title, body_md=body_md,
        card_type=card_type, structured=structured or {}, sort_order=sort_order,
    )


def update_card(s: Session, card_id: UUID, *, fields: dict) -> KnowledgeCard:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    for key, value in fields.items():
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
```

- [ ] **Step 5: Rewire `web/api.py`**

Change the import block to:

```python
from step2quant.knowledge import repository as repo
from step2quant.knowledge import service
from step2quant.knowledge.errors import ConflictError, NotFoundError, ValidationError
from step2quant.web import repository as feed_repo
```

Add a local CardDetail assembler (replaces the deleted `service.get_card_detail`), placed just above the `knowledge` router routes:

```python
def _card_detail(s: Session, card_id: UUID) -> CardDetail:
    card = repo.get_card(s, card_id)
    if card is None:
        raise NotFoundError(f"card not found: {card_id}")
    articles = [ArticleOut.model_validate(a) for a in repo.list_article_links(s, card_id)]
    backtests: list[BacktestOut] = []
    if card.strategy_id is not None:
        backtests = [
            BacktestOut.model_validate(b)
            for b in repo.list_backtests_for_strategy(s, card.strategy_id)
        ]
    detail = CardDetail.model_validate(card)
    detail.linked_articles = articles
    detail.backtests = backtests
    return detail
```

Update the route bodies that used `service.*(payload)` / `service.get_card_detail`:

```python
@knowledge.post("/domains", response_model=DomainOut, status_code=201)
def create_domain(payload: DomainCreate, s: Session = Depends(get_session)):
    domain = service.create_domain(
        s, name=payload.name, slug=payload.slug,
        description=payload.description, sort_order=payload.sort_order,
    )
    s.flush()
    return domain


@knowledge.post("/topics", response_model=TopicOut, status_code=201)
def create_topic(payload: TopicCreate, s: Session = Depends(get_session)):
    topic = service.create_topic(
        s, domain_id=payload.domain_id, name=payload.name, slug=payload.slug,
        description=payload.description, sort_order=payload.sort_order,
    )
    s.flush()
    return topic


@knowledge.post("/cards", response_model=CardDetail, status_code=201)
def create_card(payload: CardCreate, s: Session = Depends(get_session)):
    card = service.create_card(
        s, topic_id=payload.topic_id, title=payload.title, body_md=payload.body_md,
        slug=payload.slug, card_type=payload.card_type, structured=payload.structured,
        sort_order=payload.sort_order,
    )
    s.flush()
    return _card_detail(s, card.id)


@knowledge.get("/cards/{card_id}", response_model=CardDetail)
def get_card(card_id: UUID, s: Session = Depends(get_session)):
    return _card_detail(s, card_id)


@knowledge.patch("/cards/{card_id}", response_model=CardDetail)
def update_card(card_id: UUID, payload: CardUpdate, s: Session = Depends(get_session)):
    service.update_card(s, card_id, fields=payload.model_dump(exclude_unset=True))
    s.flush()
    return _card_detail(s, card_id)


@knowledge.put("/cards/{card_id}/strategy", response_model=CardDetail)
def set_strategy(card_id: UUID, payload: StrategyLink, s: Session = Depends(get_session)):
    service.set_card_strategy(s, card_id, payload.strategy_id)
    s.flush()
    return _card_detail(s, card_id)
```

Change the two **feed** routes to use `feed_repo`: `feed_sources` → `feed_repo.list_sources(s)`; `feed_articles` → `feed_repo.list_articles(...)`. The feed article-detail route keeps `repo.get_article` (now from `knowledge.repository`).

Add a `ValidationError` exception handler in `create_app` next to the existing ones (it is imported now; first raised in Task 2):

```python
    @app.exception_handler(ValidationError)
    def _validation(_request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})
```

- [ ] **Step 6: Delete `web/service.py`, relocate + adjust tests**

```bash
git rm src/step2quant/web/service.py
mkdir -p tests/knowledge
touch tests/knowledge/__init__.py
git mv tests/web/test_repository.py tests/knowledge/test_repository.py
git mv tests/web/test_service.py tests/knowledge/test_service.py
```

Create `tests/knowledge/conftest.py` (seedless engine/session fixtures — seeding is added in Task 2):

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
```

In `tests/knowledge/test_repository.py`: change `from step2quant.web import repository as repo` → `from step2quant.knowledge import repository as repo`.

In `tests/knowledge/test_service.py`:
- imports: `from step2quant.knowledge import service`; `from step2quant.knowledge.errors import ConflictError, NotFoundError`; drop `schemas` and the `CardCreate` import.
- Convert the Pydantic-payload calls to plain params:
  - `service.create_card(session, CardCreate(topic_id=t.id, title="Hello World", body_md="b"))` → `service.create_card(session, topic_id=t.id, title="Hello World", body_md="b")`
  - the two duplicate-slug `create_card` calls likewise.
  - `CardCreate(topic_id=t.id, title="C", body_md="b", card_type="strategy")` → plain params.
- **Delete** the three tests that call `service.get_card_detail` (`test_create_card_derives_slug_and_assembles_detail`, `test_get_card_detail_missing_raises_notfound`, `test_card_detail_includes_backtests_for_linked_strategy`) — that path is now covered by `tests/web/test_knowledge_api.py::test_domain_topic_card_happy_path` and `test_get_missing_card_returns_404`. Keep `slugify` + duplicate-conflict + create tests.
- **Move** the two schema tests (`test_card_create_defaults`, `test_domain_create_requires_name`) into a new `tests/web/test_schemas.py`:

```python
import pytest

from step2quant.web import schemas


def test_card_create_defaults():
    payload = schemas.CardCreate(title="Hello World", body_md="x")
    assert payload.card_type == "basic"
    assert payload.structured == {}
    assert payload.slug is None


def test_domain_create_requires_name():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        schemas.DomainCreate(name="")
```

- [ ] **Step 7: Run tests + lint, then commit**

Run: `uv run pytest tests/knowledge tests/web -q`
Expected: PASS.
Run: `uv run ruff check src/step2quant/knowledge src/step2quant/web tests/knowledge tests/web`
Expected: `All checks passed!`

```bash
git add -A
git commit -m "refactor(knowledge): extract knowledge/ package from web/

Move repository+service+errors into a core-only knowledge/ package; web
becomes a thin adapter. No behavior change.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 2: Dynamic `card_type` — model, migration, validation, upserts

Adds the `KnowledgeCardType` model + migration, the card-type repo/service functions, card-type validation, and the `upsert_*` helpers the CLI will use. Seeds the test fixtures so both suites stay green.

**Files:**
- Modify: `src/step2quant/core/models.py`, `src/step2quant/knowledge/repository.py`, `src/step2quant/knowledge/service.py`, `tests/knowledge/conftest.py`, `tests/web/conftest.py`
- Create: `migrations/versions/003_card_types.py`, `tests/knowledge/test_card_types.py`

- [ ] **Step 1: Add the model + change the column**

In `src/step2quant/core/models.py`, add near the other knowledge models:

```python
class KnowledgeCardType(Base):
    __tablename__ = "knowledge_card_types"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
```

Change `KnowledgeCard.card_type` from the enum to a string (keep the `default="basic"`):

```python
    card_type: Mapped[str] = mapped_column(String(64), default="basic", nullable=False)
```

- [ ] **Step 2: Add card-type repo functions**

Append to `src/step2quant/knowledge/repository.py` (add `KnowledgeCardType` to the `core.models` import at the top):

```python
# --- card types ---

def list_card_types(s: Session) -> list[KnowledgeCardType]:
    return list(
        s.scalars(
            select(KnowledgeCardType).order_by(KnowledgeCardType.sort_order, KnowledgeCardType.name)
        )
    )


def get_card_type_by_slug(s: Session, slug: str) -> KnowledgeCardType | None:
    return s.scalars(select(KnowledgeCardType).where(KnowledgeCardType.slug == slug)).first()


def create_card_type(
    s: Session, *, slug: str, name: str, description: str | None, sort_order: int
) -> KnowledgeCardType:
    ct = KnowledgeCardType(slug=slug, name=name, description=description, sort_order=sort_order)
    s.add(ct)
    return ct
```

- [ ] **Step 3: Add card-type + upsert + validation to the service**

In `src/step2quant/knowledge/service.py`:
- add `ValidationError` to the errors import: `from step2quant.knowledge.errors import ConflictError, NotFoundError, ValidationError`
- add the card-type functions, a `_validate_card_type` helper, the `upsert_*` helpers, and wire validation into `create_card`/`update_card`:

```python
DEFAULT_CARD_TYPES = [("basic", "Basic"), ("strategy", "Strategy")]


def list_card_types(s: Session):
    return repo.list_card_types(s)


def create_card_type(
    s: Session, *, slug: str, name: str, description: str | None = None, sort_order: int = 0,
):
    if repo.get_card_type_by_slug(s, slug) is not None:
        raise ConflictError(f"card type already exists: {slug}")
    return repo.create_card_type(
        s, slug=slug, name=name, description=description, sort_order=sort_order
    )


def seed_default_card_types(s: Session) -> None:
    """Insert basic/strategy if absent. Idempotent."""
    for slug, name in DEFAULT_CARD_TYPES:
        if repo.get_card_type_by_slug(s, slug) is None:
            repo.create_card_type(s, slug=slug, name=name, description=None, sort_order=0)


def _validate_card_type(s: Session, card_type: str) -> None:
    if repo.get_card_type_by_slug(s, card_type) is None:
        raise ValidationError(f"unknown card_type: {card_type} — run `type add` first")


def upsert_domain(
    s: Session, *, name: str, slug: str | None = None, description: str | None = None,
    sort_order: int = 0,
) -> tuple[KnowledgeDomain, bool]:
    slug = slug or slugify(name)
    existing = repo.get_domain_by_slug(s, slug)
    if existing is None:
        return repo.create_domain(
            s, slug=slug, name=name, description=description, sort_order=sort_order
        ), True
    existing.name, existing.description, existing.sort_order = name, description, sort_order
    return existing, False


def upsert_topic(
    s: Session, *, domain_id: UUID, name: str, slug: str | None = None,
    description: str | None = None, sort_order: int = 0,
) -> tuple[KnowledgeTopic, bool]:
    slug = slug or slugify(name)
    existing = next((t for t in repo.list_topics_for_domain(s, domain_id) if t.slug == slug), None)
    if existing is None:
        return repo.create_topic(
            s, domain_id=domain_id, slug=slug, name=name, description=description, sort_order=sort_order
        ), True
    existing.name, existing.description, existing.sort_order = name, description, sort_order
    return existing, False


def upsert_card(
    s: Session, *, topic_id: UUID, title: str, body_md: str, slug: str | None = None,
    card_type: str = "basic", structured: dict | None = None, sort_order: int = 0,
) -> tuple[KnowledgeCard, bool]:
    _validate_card_type(s, card_type)
    slug = slug or slugify(title)
    existing = next((c for c in repo.list_cards_for_topic(s, topic_id) if c.slug == slug), None)
    if existing is None:
        return repo.create_card(
            s, topic_id=topic_id, slug=slug, title=title, body_md=body_md,
            card_type=card_type, structured=structured or {}, sort_order=sort_order,
        ), True
    existing.title = title
    existing.body_md = body_md
    existing.card_type = card_type
    existing.structured = structured or {}
    existing.sort_order = sort_order
    return existing, False
```

Then add `_validate_card_type(s, card_type)` calls: in `create_card` right after the `get_topic` check, and in `update_card` guarded by `if "card_type" in fields and fields["card_type"] is not None:`.

- [ ] **Step 4: Seed card types in both test fixtures**

In `tests/knowledge/conftest.py`, change the `session` fixture body to seed defaults:

```python
@pytest.fixture
def session(engine):
    from step2quant.knowledge import service
    s = Session(engine)
    service.seed_default_card_types(s)
    s.flush()
    try:
        yield s
    finally:
        s.close()
```

In `tests/web/conftest.py`, in the `client` fixture after `app = create_app()`, seed defaults against the test engine:

```python
    from step2quant.knowledge import service as kservice
    seed_s = Session(engine)
    kservice.seed_default_card_types(seed_s)
    seed_s.commit()
    seed_s.close()
```

- [ ] **Step 5: Write card-type tests**

Create `tests/knowledge/test_card_types.py`:

```python
import pytest

from step2quant.knowledge import repository as repo
from step2quant.knowledge import service
from step2quant.knowledge.errors import ConflictError, ValidationError


def test_seed_is_idempotent(session):
    service.seed_default_card_types(session)  # fixture already seeded once
    session.flush()
    assert sorted(ct.slug for ct in repo.list_card_types(session)) == ["basic", "strategy"]


def test_create_card_type_then_use_it(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    service.create_card_type(session, slug="concept", name="Concept")
    session.flush()
    card = service.create_card(session, topic_id=t.id, title="X", body_md="b", card_type="concept")
    session.flush()
    assert card.card_type == "concept"


def test_unknown_card_type_rejected(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0)
    session.flush()
    with pytest.raises(ValidationError):
        service.create_card(session, topic_id=t.id, title="X", body_md="b", card_type="nope")


def test_duplicate_card_type_conflict(session):
    with pytest.raises(ConflictError):
        service.create_card_type(session, slug="basic", name="Basic again")
```

- [ ] **Step 6: Write the Alembic migration**

Create `migrations/versions/003_card_types.py`:

```python
"""dynamic card types

Revision ID: 003
Revises: 002
Create Date: 2026-06-06 00:00:00.000000
"""
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, Sequence[str], None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    card_types = op.create_table(
        "knowledge_card_types",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.bulk_insert(
        card_types,
        [
            {"id": uuid.uuid4(), "slug": "basic", "name": "Basic", "sort_order": 0},
            {"id": uuid.uuid4(), "slug": "strategy", "name": "Strategy", "sort_order": 1},
        ],
    )
    op.alter_column(
        "knowledge_cards", "card_type",
        type_=sa.String(length=64),
        existing_nullable=False,
        postgresql_using="card_type::text",
        server_default="basic",
    )
    op.execute("DROP TYPE card_type")


def downgrade() -> None:
    card_type = sa.Enum("basic", "strategy", name="card_type")
    card_type.create(op.get_bind(), checkfirst=True)
    op.alter_column(
        "knowledge_cards", "card_type",
        type_=card_type,
        existing_nullable=False,
        postgresql_using="card_type::card_type",
        server_default=None,
    )
    op.drop_table("knowledge_card_types")
```

- [ ] **Step 7: Run tests + verify migration on a throwaway DB**

Run: `uv run pytest tests/knowledge tests/web -q`
Expected: PASS (includes the new card-type tests; web card-creation tests still pass thanks to fixture seeding).

Run:
```bash
docker compose up -d postgres
sleep 3
export STEP2QUANT_DB_URL='postgresql+psycopg://step2quant:step2quant_dev@localhost:5433/step2quant'
uv run alembic upgrade head && uv run alembic downgrade 002 && uv run alembic upgrade head
docker compose down
```
Expected: upgrade → downgrade → upgrade all succeed.

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "feat(knowledge): dynamic card_type via knowledge_card_types lookup

Replace the card_type enum with a varchar validated against a seeded
lookup table; add upsert helpers + migration (enum->varchar + seed).

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 3: Web API — `GET /api/card-types` + schema string type

**Files:**
- Modify: `src/step2quant/web/schemas.py`, `src/step2quant/web/api.py`
- Test: `tests/web/test_card_types_api.py`

- [ ] **Step 1: Write the failing test**

Create `tests/web/test_card_types_api.py`:

```python
def test_list_card_types_returns_seeded(client):
    res = client.get("/api/card-types")
    assert res.status_code == 200
    slugs = sorted(ct["slug"] for ct in res.json())
    assert slugs == ["basic", "strategy"]
```

(The `client` fixture already seeds defaults — added in Task 2 Step 4.)

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/web/test_card_types_api.py -q`
Expected: FAIL — 404 (no `/api/card-types` route).

- [ ] **Step 3: Update schemas + add the route**

In `src/step2quant/web/schemas.py`: change `CardType = Literal["basic", "strategy"]` to `CardType = str`, **remove the now-unused `from typing import Literal` import**, and add:

```python
class CardTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    name: str
    description: str | None
```

In `src/step2quant/web/api.py`, add `CardTypeOut` to the schemas import block and add the route to the `knowledge` router:

```python
@knowledge.get("/card-types", response_model=list[CardTypeOut])
def list_card_types(s: Session = Depends(get_session)):
    return repo.list_card_types(s)
```

- [ ] **Step 4: Run to verify it passes + lint**

Run: `uv run pytest tests/web/test_card_types_api.py -q`
Expected: PASS.
Run: `uv run ruff check src/step2quant/web`
Expected: `All checks passed!` (confirms no unused `Literal`).

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/web/schemas.py src/step2quant/web/api.py tests/web/test_card_types_api.py
git commit -m "feat(web): GET /api/card-types; card_type schema is a free string

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 4: The `step2quant-knowledge` CLI

**Files:**
- Create: `src/step2quant/knowledge/cli.py`
- Modify: `pyproject.toml` (`[project.scripts]`)
- Test: `tests/knowledge/test_cli.py`

- [ ] **Step 1: Write failing tests for the import-tree core**

Create `tests/knowledge/test_cli.py`:

```python
from pathlib import Path

import pytest

from step2quant.knowledge import repository as repo
from step2quant.knowledge.cli import import_tree, parse_frontmatter
from step2quant.knowledge.errors import ValidationError


def test_parse_frontmatter_preserves_body_with_dashes():
    text = "---\ntitle: T\ncard_type: basic\n---\n# Heading\n\nbody\n\n---\n\nmore\n"
    meta, body = parse_frontmatter(text)
    assert meta == {"title": "T", "card_type": "basic"}
    assert body == "# Heading\n\nbody\n\n---\n\nmore\n"


def test_parse_frontmatter_absent():
    text = "# no frontmatter\n"
    meta, body = parse_frontmatter(text)
    assert meta == {}
    assert body == text


def _write_tree(root: Path):
    card = root / "量化基础" / "因子模型" / "动量因子.md"
    card.parent.mkdir(parents=True)
    card.write_text("---\ntitle: 动量因子\ncard_type: basic\n---\n# 动量因子\n正文\n", encoding="utf-8")


def test_import_tree_creates_then_idempotent(session, tmp_path):
    _write_tree(tmp_path)
    summary1 = import_tree(session, tmp_path)
    session.flush()
    assert summary1["cards_created"] == 1
    domains = repo.list_domains(session)
    assert [d.slug for d in domains] == ["量化基础"]
    topic = repo.list_topics_for_domain(session, domains[0].id)[0]
    card = repo.list_cards_for_topic(session, topic.id)[0]
    assert card.title == "动量因子"
    assert card.body_md == "# 动量因子\n正文\n"

    summary2 = import_tree(session, tmp_path)
    session.flush()
    assert summary2["cards_created"] == 0
    assert summary2["cards_updated"] == 1
    assert len(repo.list_cards_for_topic(session, topic.id)) == 1


def test_import_tree_unknown_type_raises(session, tmp_path):
    card = tmp_path / "d" / "t" / "c.md"
    card.parent.mkdir(parents=True)
    card.write_text("---\ntitle: C\ncard_type: nope\n---\nbody\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        import_tree(session, tmp_path)
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/knowledge/test_cli.py -q`
Expected: FAIL — `ModuleNotFoundError: step2quant.knowledge.cli`.

- [ ] **Step 3: Implement `knowledge/cli.py`**

Create `src/step2quant/knowledge/cli.py`:

```python
"""`step2quant-knowledge` CLI: manage the knowledge base + batch import/export.

Thin Click adapter over knowledge.service / knowledge.repository. core/knowledge only.
"""
from __future__ import annotations

import json
from pathlib import Path

import click
import yaml
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.core.db import session_scope
from step2quant.knowledge import repository as repo
from step2quant.knowledge import service


# --- markdown frontmatter ---

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """(meta, body). Frontmatter only when the first line is '---'; split at the first
    closing '---' line. Everything after is body verbatim (body '---' preserved)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            meta = yaml.safe_load("".join(lines[1:i])) or {}
            return (meta if isinstance(meta, dict) else {}), "".join(lines[i + 1:])
    return {}, text


def _meta_str(meta: dict, key: str) -> str | None:
    v = meta.get(key)
    return None if v is None else str(v)


def _read_sidecar(path: Path) -> dict:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


# --- import / export ---

def import_tree(s: Session, root: Path) -> dict:
    """Upsert a knowledge/<domain>/<topic>/<card>.md tree. One pass; caller commits."""
    summary = {k: 0 for k in (
        "domains_created", "domains_updated", "topics_created", "topics_updated",
        "cards_created", "cards_updated",
    )}
    for domain_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        dmeta = _read_sidecar(domain_dir / "_domain.yaml")
        domain, created = service.upsert_domain(
            s, name=dmeta.get("name", domain_dir.name), slug=dmeta.get("slug"),
            description=dmeta.get("description"), sort_order=int(dmeta.get("sort_order", 0)),
        )
        s.flush()
        summary["domains_created" if created else "domains_updated"] += 1
        for topic_dir in sorted(p for p in domain_dir.iterdir() if p.is_dir()):
            tmeta = _read_sidecar(topic_dir / "_topic.yaml")
            topic, tcreated = service.upsert_topic(
                s, domain_id=domain.id, name=tmeta.get("name", topic_dir.name),
                slug=tmeta.get("slug"), description=tmeta.get("description"),
                sort_order=int(tmeta.get("sort_order", 0)),
            )
            s.flush()
            summary["topics_created" if tcreated else "topics_updated"] += 1
            for card_file in sorted(topic_dir.glob("*.md")):
                if card_file.name.startswith("_"):
                    continue
                meta, body = parse_frontmatter(card_file.read_text(encoding="utf-8"))
                _, ccreated = service.upsert_card(
                    s, topic_id=topic.id, title=_meta_str(meta, "title") or card_file.stem,
                    body_md=body, slug=_meta_str(meta, "slug"),
                    card_type=_meta_str(meta, "card_type") or "basic",
                    structured=meta.get("structured") or {}, sort_order=int(meta.get("sort_order", 0)),
                )
                s.flush()
                summary["cards_created" if ccreated else "cards_updated"] += 1
    return summary


def export_tree(s: Session, root: Path) -> int:
    count = 0
    for domain in repo.list_domains(s):
        for topic in repo.list_topics_for_domain(s, domain.id):
            tdir = root / domain.slug / topic.slug
            tdir.mkdir(parents=True, exist_ok=True)
            for card in repo.list_cards_for_topic(s, topic.id):
                meta = {"title": card.title, "slug": card.slug, "card_type": card.card_type}
                if card.structured:
                    meta["structured"] = card.structured
                if card.sort_order:
                    meta["sort_order"] = card.sort_order
                fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).strip()
                (tdir / f"{card.slug}.md").write_text(
                    f"---\n{fm}\n---\n{card.body_md}", encoding="utf-8"
                )
                count += 1
    return count


# --- Click surface ---

@click.group()
@click.option("--db-url", envvar="STEP2QUANT_DB_URL", default=None,
              help="Postgres URL. Falls back to settings.db_url if unset.")
@click.pass_context
def main(ctx: click.Context, db_url: str | None) -> None:
    from step2quant.core.config import load_settings
    from step2quant.core.db import create_engine_from_url
    ctx.obj = create_engine_from_url(db_url or load_settings().db_url)


def _resolve_domain(s: Session, ref: str):
    d = repo.get_domain_by_slug(s, ref)
    if d is None:
        raise click.ClickException(f"domain not found: {ref}")
    return d


def _resolve_topic(s: Session, domain_ref: str, topic_ref: str):
    d = _resolve_domain(s, domain_ref)
    t = next((t for t in repo.list_topics_for_domain(s, d.id) if t.slug == topic_ref), None)
    if t is None:
        raise click.ClickException(f"topic not found: {domain_ref}/{topic_ref}")
    return t


@main.command(name="import")
@click.argument("directory", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.pass_obj
def import_cmd(engine: Engine, directory: Path) -> None:
    """Sync a Markdown tree into the DB (upsert; no deletions)."""
    with session_scope(engine) as s:
        summary = import_tree(s, directory)
    click.echo(json.dumps(summary, ensure_ascii=False))


@main.command(name="export")
@click.argument("directory", type=click.Path(file_okay=False, path_type=Path))
@click.pass_obj
def export_cmd(engine: Engine, directory: Path) -> None:
    """Write the knowledge base out as a Markdown tree."""
    with session_scope(engine) as s:
        n = export_tree(s, directory)
    click.echo(f"exported {n} cards to {directory}")


@main.group()
def domain() -> None:
    """Manage domains."""


@domain.command(name="add")
@click.option("--name", required=True)
@click.option("--slug", default=None)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def domain_add(engine, name, slug, description, sort_order):
    with session_scope(engine) as s:
        d = service.create_domain(s, name=name, slug=slug, description=description, sort_order=sort_order)
        s.flush()
        click.echo(d.slug)


@domain.command(name="list")
@click.pass_obj
def domain_list(engine):
    with session_scope(engine) as s:
        for d in repo.list_domains(s):
            click.echo(f"{d.slug}\t{d.name}")


@main.group()
def topic() -> None:
    """Manage topics."""


@topic.command(name="add")
@click.option("--domain", "domain_ref", required=True)
@click.option("--name", required=True)
@click.option("--slug", default=None)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def topic_add(engine, domain_ref, name, slug, description, sort_order):
    with session_scope(engine) as s:
        d = _resolve_domain(s, domain_ref)
        t = service.create_topic(
            s, domain_id=d.id, name=name, slug=slug, description=description, sort_order=sort_order
        )
        s.flush()
        click.echo(f"{d.slug}/{t.slug}")


@topic.command(name="list")
@click.option("--domain", "domain_ref", default=None)
@click.pass_obj
def topic_list(engine, domain_ref):
    with session_scope(engine) as s:
        domains = [_resolve_domain(s, domain_ref)] if domain_ref else repo.list_domains(s)
        for d in domains:
            for t in repo.list_topics_for_domain(s, d.id):
                click.echo(f"{d.slug}/{t.slug}\t{t.name}")


@main.group()
def card() -> None:
    """Manage cards."""


@card.command(name="add")
@click.option("--domain", "domain_ref", required=True)
@click.option("--topic", "topic_ref", required=True)
@click.option("--title", required=True)
@click.option("--type", "card_type", default="basic")
@click.option("--body", default=None)
@click.option("--body-file", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--slug", default=None)
@click.option("--structured", default=None, help="JSON object")
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def card_add(engine, domain_ref, topic_ref, title, card_type, body, body_file, slug, structured, sort_order):
    if body_file is not None:
        body = body_file.read_text(encoding="utf-8")
    if body is None:
        raise click.ClickException("provide --body or --body-file")
    structured_dict = json.loads(structured) if structured else {}
    with session_scope(engine) as s:
        t = _resolve_topic(s, domain_ref, topic_ref)
        c = service.create_card(
            s, topic_id=t.id, title=title, body_md=body, slug=slug,
            card_type=card_type, structured=structured_dict, sort_order=sort_order,
        )
        s.flush()
        click.echo(c.slug)


@card.command(name="list")
@click.option("--domain", "domain_ref", required=True)
@click.option("--topic", "topic_ref", required=True)
@click.pass_obj
def card_list(engine, domain_ref, topic_ref):
    with session_scope(engine) as s:
        t = _resolve_topic(s, domain_ref, topic_ref)
        for c in repo.list_cards_for_topic(s, t.id):
            click.echo(f"{c.slug}\t[{c.card_type}]\t{c.title}")


@card.command(name="rm")
@click.option("--domain", "domain_ref", required=True)
@click.option("--topic", "topic_ref", required=True)
@click.argument("slug")
@click.pass_obj
def card_rm(engine, domain_ref, topic_ref, slug):
    with session_scope(engine) as s:
        t = _resolve_topic(s, domain_ref, topic_ref)
        c = next((c for c in repo.list_cards_for_topic(s, t.id) if c.slug == slug), None)
        if c is None:
            raise click.ClickException(f"card not found: {domain_ref}/{topic_ref}/{slug}")
        repo.delete_card(s, c.id)
    click.echo(f"removed {slug}")


@main.group(name="type")
def type_() -> None:
    """Manage card types (类别)."""


@type_.command(name="add")
@click.option("--slug", required=True)
@click.option("--name", required=True)
@click.option("--description", default=None)
@click.option("--sort", "sort_order", default=0, type=int)
@click.pass_obj
def type_add(engine, slug, name, description, sort_order):
    with session_scope(engine) as s:
        service.create_card_type(s, slug=slug, name=name, description=description, sort_order=sort_order)
    click.echo(slug)


@type_.command(name="list")
@click.pass_obj
def type_list(engine):
    with session_scope(engine) as s:
        for ct in repo.list_card_types(s):
            click.echo(f"{ct.slug}\t{ct.name}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run to verify it passes**

Run: `uv run pytest tests/knowledge/test_cli.py -q`
Expected: PASS (4 tests).

- [ ] **Step 5: Register the console script**

In `pyproject.toml`, add under `[project.scripts]`:

```toml
step2quant-knowledge = "step2quant.knowledge.cli:main"
```

Run: `uv sync && uv run step2quant-knowledge --help`
Expected: shows the command group (import, export, card, domain, topic, type).

- [ ] **Step 6: Lint + commit**

Run: `uv run ruff check src/step2quant/knowledge tests/knowledge`
Expected: `All checks passed!`

```bash
git add src/step2quant/knowledge/cli.py pyproject.toml uv.lock tests/knowledge/test_cli.py
git commit -m "feat(knowledge): step2quant-knowledge CLI (import/export + CRUD)

Markdown-tree batch import (idempotent upsert), single-add for
domains/topics/cards, and card-type management.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 5: Frontend — dynamic card-type dropdown

**Files:**
- Modify: `frontend/src/api.js`, `frontend/src/views/CardEditor.vue`

- [ ] **Step 1: Add the API call**

In `frontend/src/api.js`, add to the `api` object (after `search`):

```javascript
  cardTypes: () => request('/card-types'),
```

- [ ] **Step 2: Fetch + render the types in CardEditor**

In `frontend/src/views/CardEditor.vue`:
- add `const cardTypes = ref([])` next to the other refs;
- inside `onMounted`, add `cardTypes.value = await api.cardTypes()`;
- replace the hardcoded `<select>` line:

```html
      <select v-model="form.card_type"><option value="basic">basic</option><option value="strategy">strategy</option></select>
```
with:
```html
      <select v-model="form.card_type">
        <option v-for="t in cardTypes" :key="t.slug" :value="t.slug">{{ t.name }}</option>
      </select>
```

(The `structured` editor stays gated on `form.card_type === 'strategy'`.)

- [ ] **Step 3: Build + test**

Run: `cd frontend && npm run build`
Expected: build succeeds.
Run: `cd frontend && npm run test`
Expected: existing smoke test passes.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api.js frontend/src/views/CardEditor.vue
git commit -m "feat(frontend): card type dropdown fetches /api/card-types

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 6: Docs + final verification

**Files:**
- Modify: `CLAUDE.md`, `README.md`

- [ ] **Step 1: Update CLAUDE.md**

Under "Architecture map" add:

```
- `src/step2quant/knowledge/` — shared knowledge-base domain: `repository.py`, `service.py`,
  `errors.py` (taxonomy + cards + card types) and `cli.py` (the `step2quant-knowledge` CLI).
  Depends on `core/` only.
```

Under "Coupling rules (must hold)" add:

```
- `knowledge/` imports `core/` only. Both `web/` and the knowledge CLI import `core/` +
  `knowledge/`. `pipeline/` never imports `web`/`knowledge`.
```

Under "Commands" add:

```
- Knowledge CLI: `uv run step2quant-knowledge import <dir>` · `… card add …` · `… type add …`
```

- [ ] **Step 2: Add a README "Knowledge CLI" section**

After the "Web console" section in `README.md`, add a subsection with this content:

````markdown
## Knowledge CLI

Author the knowledge base from the command line (`step2quant-knowledge`, reads
`STEP2QUANT_DB_URL`).

```bash
# Batch import a Markdown tree (idempotent upsert; never deletes)
uv run step2quant-knowledge import knowledge/
uv run step2quant-knowledge export knowledge/        # round-trip the DB back to files

# Single-add + listing
uv run step2quant-knowledge domain add --name 量化基础
uv run step2quant-knowledge topic  add --domain 量化基础 --name 因子模型
uv run step2quant-knowledge card   add --domain 量化基础 --topic 因子模型 --title 动量因子 --body-file note.md
uv run step2quant-knowledge type   add --slug concept --name Concept   # 新增卡片类别
uv run step2quant-knowledge card   list --domain 量化基础 --topic 因子模型
```

Markdown tree layout — directories are the taxonomy, one `.md` per card:

```
knowledge/
  量化基础/            # domain  (optional _domain.yaml: name/slug/description/sort_order)
    因子模型/          # topic   (optional _topic.yaml)
      动量因子.md       # card: YAML frontmatter (title/slug/card_type/structured/sort_order) + body
```

`card_type` must already exist — run `type add` first (`import` fails fast on an unknown
type). Card bodies are Markdown text; absolute-URL images render in the web console, local
file attachments are out of scope.
````

- [ ] **Step 3: Full suite**

Run: `uv run pytest -m "not health" -q`
Expected: PASS.

- [ ] **Step 4: End-to-end CLI smoke against a real DB**

Run:
```bash
docker compose up -d postgres
sleep 3
export STEP2QUANT_DB_URL='postgresql+psycopg://step2quant:step2quant_dev@localhost:5433/step2quant'
uv run alembic upgrade head
mkdir -p /tmp/kb/量化基础/因子模型
printf -- '---\ntitle: 动量因子\ncard_type: concept\n---\n# 动量因子\n正文\n' > /tmp/kb/量化基础/因子模型/动量因子.md
uv run step2quant-knowledge type add --slug concept --name Concept
uv run step2quant-knowledge import /tmp/kb
uv run step2quant-knowledge import /tmp/kb     # idempotent
uv run step2quant-knowledge card list --domain 量化基础 --topic 因子模型
docker compose down
```
Expected: first import `cards_created=1`; second `cards_created=0, cards_updated=1`; `card list` shows `动量因子	[concept]	动量因子`.

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md README.md
git commit -m "docs(knowledge): CLI usage + knowledge/ coupling rules

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

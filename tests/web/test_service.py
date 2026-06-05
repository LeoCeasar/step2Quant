import pytest

from step2quant.core.models import Backtest, Strategy
from step2quant.web import repository as repo
from step2quant.web import schemas, service
from step2quant.web.errors import ConflictError, NotFoundError
from step2quant.web.schemas import CardCreate


def test_card_create_defaults():
    payload = schemas.CardCreate(title="Hello World", body_md="x")
    assert payload.card_type == "basic"
    assert payload.structured == {}
    assert payload.slug is None  # optional; service will derive it


def test_domain_create_requires_name():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        schemas.DomainCreate(name="")


def test_slugify_ascii_and_cjk():
    assert service.slugify("Moving Average 200") == "moving-average-200"
    # CJK word chars are preserved (Chinese-first knowledge base), not hashed away
    assert service.slugify("期权希腊字母") == "期权希腊字母"
    assert service.slugify("双均线 策略 v2") == "双均线-策略-v2"


def test_slugify_punctuation_only_falls_back_to_hash():
    # nothing survives -> stable, non-empty hash slug
    s = service.slugify("!!! ???")
    assert s.startswith("x-")
    assert s and all(ch.isalnum() or ch == "-" for ch in s)


def test_slugify_no_trailing_hyphen_after_truncation():
    # a long title whose 64-char boundary falls on a separator must not end with '-'
    long_title = "a" * 63 + " word"
    s = service.slugify(long_title)
    assert len(s) <= 64
    assert not s.endswith("-")


def test_create_card_derives_slug_and_assembles_detail(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()

    card = service.create_card(session, CardCreate(topic_id=t.id, title="Hello World", body_md="b"))
    session.flush()
    assert card.slug == "hello-world"

    detail = service.get_card_detail(session, card.id)
    assert detail.title == "Hello World"
    assert detail.linked_articles == []
    assert detail.backtests == []


def test_create_card_duplicate_slug_raises_conflict(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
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
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    strat = Strategy(name="MA", spec={})
    session.add(strat)
    session.flush()
    session.add(Backtest(strategy_id=strat.id, metrics={"sharpe": 1.2}))
    session.flush()
    card = service.create_card(
        session, CardCreate(topic_id=t.id, title="C", body_md="b", card_type="strategy")
    )
    session.flush()
    service.set_card_strategy(session, card.id, strat.id)
    session.flush()
    detail = service.get_card_detail(session, card.id)
    assert detail.backtests[0].metrics == {"sharpe": 1.2}

import pytest

from step2quant.knowledge import repository as repo
from step2quant.knowledge import service
from step2quant.knowledge.errors import ConflictError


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


def test_create_card_derives_slug(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()

    card = service.create_card(session, topic_id=t.id, title="Hello World", body_md="b")
    session.flush()
    assert card.slug == "hello-world"


def test_create_card_duplicate_slug_raises_conflict(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    service.create_card(session, topic_id=t.id, title="Dup", body_md="b")
    session.flush()
    with pytest.raises(ConflictError):
        service.create_card(session, topic_id=t.id, title="Dup", body_md="c")

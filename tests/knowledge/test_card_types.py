import pytest

from step2quant.knowledge import repository as repo
from step2quant.knowledge import service
from step2quant.knowledge.errors import ConflictError, ValidationError


def test_seed_is_idempotent(session):
    service.seed_default_card_types(session)
    session.flush()
    assert sorted(ct.slug for ct in repo.list_card_types(session)) == ["basic", "strategy"]


def test_create_card_type_then_use_it(session):
    domain = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    topic = repo.create_topic(
        session, domain_id=domain.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    service.create_card_type(session, slug="concept", name="Concept")
    session.flush()
    card = service.create_card(
        session, topic_id=topic.id, title="X", body_md="b", card_type="concept"
    )
    session.flush()
    assert card.card_type == "concept"


def test_unknown_card_type_rejected(session):
    domain = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    topic = repo.create_topic(
        session, domain_id=domain.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    with pytest.raises(ValidationError):
        service.create_card(session, topic_id=topic.id, title="X", body_md="b", card_type="nope")


def test_duplicate_card_type_conflict(session):
    with pytest.raises(ConflictError):
        service.create_card_type(session, slug="basic", name="Basic again")

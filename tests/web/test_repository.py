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

from datetime import UTC, date, datetime

from step2quant.core.models import Article, KnowledgeDomain, KnowledgeTopic, Source, Strategy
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
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
    session.flush()
    assert isinstance(t, KnowledgeTopic)
    rows = repo.list_topics_for_domain(session, d.id)
    assert [r.slug for r in rows] == ["t"]
    assert repo.get_domain_by_slug(session, "d").id == d.id
    assert repo.get_domain_by_slug(session, "missing") is None


def _seed_topic(session):
    d = repo.create_domain(session, slug="d", name="D", description=None, sort_order=0)
    session.flush()
    t = repo.create_topic(
        session, domain_id=d.id, slug="t", name="T", description=None, sort_order=0
    )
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

    all_rows = repo.list_articles(
        session, on_date=None, source_slug=None, q=None, limit=50, offset=0
    )
    assert {r.title for r in all_rows} == {"Alpha", "Beta"}

    day = repo.list_articles(
        session, on_date=date(2026, 6, 4), source_slug=None, q=None, limit=50, offset=0
    )
    assert [r.title for r in day] == ["Alpha"]

    by_q = repo.list_articles(session, on_date=None, source_slug=None, q="bet", limit=50, offset=0)
    assert [r.title for r in by_q] == ["Beta"]

    assert [s.slug for s in repo.list_sources(session)] == ["s"]

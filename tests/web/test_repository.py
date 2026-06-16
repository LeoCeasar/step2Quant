from datetime import UTC, date, datetime

from step2quant.core.models import Article, Source
from step2quant.web import repository as repo


def test_feed_queries(session):
    src = Source(slug="s", name="S", adapter="rss")
    session.add(src)
    session.flush()
    a1 = Article(
        source_id=src.id,
        external_id="1",
        url="http://1",
        title="Alpha",
        published_at=datetime(2026, 6, 4, 9, tzinfo=UTC),
    )
    a2 = Article(
        source_id=src.id,
        external_id="2",
        url="http://2",
        title="Beta",
        published_at=datetime(2026, 6, 3, 9, tzinfo=UTC),
    )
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

from datetime import UTC, datetime, timedelta

from step2quant.core.models import Article, Source
from tests.health.test_sources_alive import recent_article_count


def _add(session, source, *, external_id, fetched_at):
    article = Article(
        source_id=source.id,
        external_id=external_id,
        url=f"https://example.com/{external_id}",
        title=external_id,
        fetched_at=fetched_at,
    )
    session.add(article)
    session.flush()


def test_counts_only_recent_articles_for_the_given_source(session):
    now = datetime.now(UTC)
    wanted = Source(slug="wanted", name="Wanted", adapter="rss")
    other = Source(slug="other", name="Other", adapter="rss")
    session.add_all([wanted, other])
    session.flush()

    _add(session, wanted, external_id="fresh", fetched_at=now - timedelta(days=2))
    _add(session, wanted, external_id="stale", fetched_at=now - timedelta(days=30))
    _add(session, other, external_id="other-fresh", fetched_at=now - timedelta(days=1))
    session.flush()

    assert recent_article_count(session, "wanted", days=7) == 1


def test_returns_zero_when_no_recent_articles(session):
    source = Source(slug="quiet", name="Quiet", adapter="rss")
    session.add(source)
    session.flush()
    _add(
        session,
        source,
        external_id="old",
        fetched_at=datetime.now(UTC) - timedelta(days=40),
    )
    session.flush()

    assert recent_article_count(session, "quiet", days=7) == 0

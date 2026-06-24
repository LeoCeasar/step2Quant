from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from step2quant.core.models import Article, Source
from step2quant.signals.summary import summarize_pending_articles


class FakeClient:
    model = "fake"

    def __init__(self):
        self.calls = 0

    def summarize_article(self, payload):
        self.calls += 1
        return f"摘要:{payload['title']}"


class SometimesFailingClient(FakeClient):
    def summarize_article(self, payload):
        self.calls += 1
        if payload["title"] == "T-bad":
            raise TimeoutError("provider timeout")
        return f"摘要:{payload['title']}"


def _article(session, source, *, ext, fetched_at, summary=None):
    article = Article(
        source_id=source.id,
        external_id=ext,
        url=f"https://e/{ext}",
        title=f"T-{ext}",
        fetched_at=fetched_at,
        ai_summary=summary,
    )
    session.add(article)
    session.flush()
    return article


def test_summarizes_recent_unsummarized_and_writes_columns(session):
    source = Source(slug="s", name="S", adapter="rss")
    session.add(source)
    session.flush()
    now = datetime.now(UTC)
    fresh = _article(session, source, ext="fresh", fetched_at=now - timedelta(days=1))
    _article(session, source, ext="old", fetched_at=now - timedelta(days=30))
    _article(session, source, ext="done", fetched_at=now, summary="已存在")
    session.flush()

    count = summarize_pending_articles(session, FakeClient(), limit=10, max_age_days=7)

    assert count == 1
    got = session.get(Article, fresh.id)
    assert got.ai_summary == "摘要:T-fresh"
    assert got.ai_summary_at is not None


def test_respects_limit(session):
    source = Source(slug="s2", name="S2", adapter="rss")
    session.add(source)
    session.flush()
    now = datetime.now(UTC)
    for i in range(5):
        _article(session, source, ext=f"a{i}", fetched_at=now - timedelta(hours=i))
    session.flush()

    count = summarize_pending_articles(session, FakeClient(), limit=2, max_age_days=7)

    assert count == 2
    remaining = session.scalars(
        select(Article).where(Article.ai_summary.is_(None))
    ).all()
    assert len(remaining) == 3


def test_skips_failed_articles_and_continues(session):
    source = Source(slug="s3", name="S3", adapter="rss")
    session.add(source)
    session.flush()
    now = datetime.now(UTC)
    bad = _article(session, source, ext="bad", fetched_at=now)
    good = _article(session, source, ext="good", fetched_at=now - timedelta(minutes=1))
    session.flush()

    count = summarize_pending_articles(
        session,
        SometimesFailingClient(),
        limit=10,
        max_age_days=7,
    )

    assert count == 1
    assert session.get(Article, bad.id).ai_summary is None
    assert session.get(Article, good.id).ai_summary == "摘要:T-good"

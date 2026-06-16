from datetime import UTC, datetime

from step2quant.core.models import Article, Source


def _seed(session):
    src = Source(
        slug="ssrn",
        name="SSRN",
        adapter="ssrn",
        source_type="research",
        region="US",
        asset_scope=["us_equity"],
        reliability_weight=7,
        legal_mode="metadata",
        priority=60,
        poll_interval_minutes=1440,
    )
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
    assert sources[0]["source_type"] == "research"
    assert sources[0]["asset_scope"] == ["us_equity"]
    assert sources[0]["reliability_weight"] == 7


def test_feed_article_detail_404(client):
    import uuid
    assert client.get(f"/api/feed/articles/{uuid.uuid4()}").status_code == 404

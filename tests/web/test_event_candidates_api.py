from datetime import UTC, datetime

from step2quant.core.models import (
    Article,
    ArticleAnalysis,
    EventCandidate,
    NewsCluster,
    NewsClusterArticle,
    Source,
)


def _seed_cluster(session):
    source = Source(slug="sec", name="SEC", adapter="rss")
    session.add(source)
    session.flush()
    articles = [
        Article(
            source_id=source.id,
            external_id=f"a{idx}",
            url=f"https://example.com/a{idx}",
            title=f"SEC approves Bitcoin ETF {idx}",
            published_at=datetime(2024, 1, 10, 10 + idx, tzinfo=UTC),
        )
        for idx in range(2)
    ]
    session.add_all(articles)
    session.flush()
    for article in articles:
        session.add(
            ArticleAnalysis(
                article_id=article.id,
                title_zh="SEC 批准比特币 ETF",
                summary_zh="监管批准改变机构入场通道。",
                category="crypto_regulation",
                tickers=["BTC"],
                asset_classes=["crypto"],
                final_signal_score=9,
                regime_candidate=True,
                confidence="high",
                reasoning_zh="官方监管事件。",
            )
        )
    cluster = NewsCluster(
        cluster_key="candidate",
        title="SEC 批准比特币 ETF",
        summary_zh="监管批准改变机构入场通道。",
        category="crypto_regulation",
        asset_classes=["crypto"],
        tickers=["BTC"],
        representative_article_id=articles[0].id,
        final_signal_score=9,
        article_count=2,
        source_count=1,
        first_seen_at=articles[0].published_at,
        last_seen_at=articles[1].published_at,
    )
    cluster.articles = [
        NewsClusterArticle(
            article_id=article.id,
            similarity_score=95,
            is_representative=article.id == articles[0].id,
        )
        for article in articles
    ]
    session.add(cluster)
    session.commit()
    return cluster, articles


def test_signal_cluster_creates_event_candidate(client, session):
    cluster, articles = _seed_cluster(session)

    response = client.post(f"/api/signals/{cluster.id}/event-candidate")

    assert response.status_code == 201, response.text
    candidate = response.json()
    assert candidate["cluster_id"] == str(cluster.id)
    assert candidate["title"] == "SEC 批准比特币 ETF"
    assert set(candidate["evidence_article_ids"]) == {str(article.id) for article in articles}
    assert candidate["status"] == "candidate"


def test_signal_cluster_reuses_existing_event_candidate(client, session):
    cluster, _articles = _seed_cluster(session)

    first = client.post(f"/api/signals/{cluster.id}/event-candidate")
    second = client.post(f"/api/signals/{cluster.id}/event-candidate")

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.json()["id"] == first.json()["id"]
    assert session.query(EventCandidate).filter_by(cluster_id=cluster.id).count() == 1


def test_event_candidate_list_includes_evidence_article_urls(client, session):
    cluster, articles = _seed_cluster(session)
    client.post(f"/api/signals/{cluster.id}/event-candidate")

    response = client.get("/api/event-candidates")

    assert response.status_code == 200, response.text
    candidate = response.json()[0]
    urls = {article["url"] for article in candidate["evidence_articles"]}
    assert urls == {article.url for article in articles}


def test_event_candidate_can_be_confirmed_without_deleting_signal_cluster(client, session):
    cluster, _ = _seed_cluster(session)
    candidate = client.post(f"/api/signals/{cluster.id}/event-candidate").json()

    response = client.post(f"/api/event-candidates/{candidate['id']}/confirm")

    assert response.status_code == 201, response.text
    event = response.json()
    assert event["title"] == "SEC 批准比特币 ETF"
    assert event["status"] == "confirmed"
    assert client.get(f"/api/signals/{cluster.id}").status_code == 200


def test_event_candidate_can_be_dismissed(client, session):
    cluster, _ = _seed_cluster(session)
    candidate = client.post(f"/api/signals/{cluster.id}/event-candidate").json()

    response = client.post(f"/api/event-candidates/{candidate['id']}/dismiss")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "dismissed"

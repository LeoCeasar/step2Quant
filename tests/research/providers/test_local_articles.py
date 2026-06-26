from step2quant.core.models import Article, ArticleAnalysis, Source
from step2quant.research.providers.local_articles import LocalArticlesEvidenceProvider


def _seed_analyzed_article(
    session,
    *,
    title,
    external_id,
    entities,
    tickers,
    summary_zh="分析摘要",
    final_signal_score=8,
):
    source = session.query(Source).filter_by(slug="news").one_or_none()
    if source is None:
        source = Source(slug="news", name="News", adapter="rss")
        session.add(source)
        session.flush()
    article = Article(
        source_id=source.id,
        external_id=external_id,
        url=f"https://example.com/{external_id}",
        title=title,
    )
    session.add(article)
    session.flush()
    session.add(
        ArticleAnalysis(
            article_id=article.id,
            title_zh=title,
            summary_zh=summary_zh,
            entities=entities,
            tickers=tickers,
            final_signal_score=final_signal_score,
            confidence="high",
        )
    )
    session.flush()
    return article


def test_matches_article_by_ticker(session):
    _seed_analyzed_article(
        session,
        title="Tencent quarterly beat",
        external_id="a1",
        entities=["腾讯"],
        tickers=["0700"],
    )
    provider = LocalArticlesEvidenceProvider(session=session)

    evidence = provider.search(subject_name="Tencent Holdings", ticker="0700", market="HK")

    assert len(evidence) == 1
    item = evidence[0]
    assert item.source_type == "local_news"
    assert item.url == "https://example.com/a1"
    assert item.article_id is not None
    assert item.claim == "分析摘要"
    assert item.confidence == "high"


def test_matches_article_by_subject_name_entity(session):
    _seed_analyzed_article(
        session,
        title="Some headline",
        external_id="a2",
        entities=["Tencent"],
        tickers=[],
        final_signal_score=5,
    )
    provider = LocalArticlesEvidenceProvider(session=session)

    evidence = provider.search(subject_name="Tencent", ticker=None, market=None)

    assert len(evidence) == 1
    assert evidence[0].confidence == "medium"


def test_no_match_returns_empty_with_warning(session):
    _seed_analyzed_article(
        session,
        title="Unrelated company",
        external_id="a3",
        entities=["Apple"],
        tickers=["AAPL"],
    )
    provider = LocalArticlesEvidenceProvider(session=session)

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert evidence == []
    assert provider.warnings


def test_respects_limit_and_orders_by_signal_score(session):
    for i in range(5):
        _seed_analyzed_article(
            session,
            title=f"Tencent news {i}",
            external_id=f"b{i}",
            entities=["Tencent"],
            tickers=["0700"],
            final_signal_score=i,
        )
    provider = LocalArticlesEvidenceProvider(session=session, limit=2)

    evidence = provider.search(subject_name="Tencent", ticker="0700", market="HK")

    assert len(evidence) == 2
    assert evidence[0].title == "Tencent news 4"
    assert evidence[1].title == "Tencent news 3"

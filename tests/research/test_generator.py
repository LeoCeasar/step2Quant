from step2quant.core.models import Article, ArticleAnalysis, Source
from step2quant.research import generator, repository
from step2quant.research.ai import FakeAIClient, ResearchLLMClient
from step2quant.research.generator import generate_report


def _seed_local_news(session, *, subject_name, ticker):
    source = Source(slug="news", name="News", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id="seed-1",
        url="https://example.com/seed-1",
        title=f"{subject_name} update",
    )
    session.add(article)
    session.flush()
    session.add(
        ArticleAnalysis(
            article_id=article.id,
            title_zh=f"{subject_name} 最新进展",
            summary_zh="本地新闻摘要。",
            entities=[subject_name],
            tickers=[ticker],
            final_signal_score=8,
            confidence="high",
        )
    )
    session.flush()


def test_generate_report_creates_agent_outputs_audit_and_markdown(session):
    _seed_local_news(session, subject_name="Tencent", ticker="0700")
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={"horizon": "3-5y"},
    )
    session.commit()

    generated = generate_report(session, report.id, user_notes="关注微信生态和AI投入")
    session.commit()

    assert generated.status == "ready"
    assert generated.recommendation in {"buy", "watch", "avoid", "insufficient_data"}
    assert "## 一句话结论" in generated.body_md
    assert "## 市场情绪" in generated.body_md
    assert "## 催化剂时间表" in generated.body_md
    assert "## 风险矩阵与否决项" in generated.body_md
    assert "## 多 Agent 分歧表" in generated.body_md
    assert generated.evidence_items
    assert generated.agent_outputs
    assert generated.audits


def test_default_ai_client_is_fake_when_ai_disabled(monkeypatch):
    class _Settings:
        class ai:
            enabled = False
            api_key = ""
            model = ""
            base_url = ""
            api_style = "chat_completions"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    assert isinstance(generator._default_ai_client(), FakeAIClient)


def test_default_providers_includes_web_search_when_tavily_key_set(session, monkeypatch):
    from step2quant.research.providers.local_articles import LocalArticlesEvidenceProvider
    from step2quant.research.providers.web_search import WebSearchEvidenceProvider

    class _Settings:
        tavily_api_key = "tvly-x"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    providers = generator._default_providers(report, session)
    assert any(isinstance(p, LocalArticlesEvidenceProvider) for p in providers)
    assert any(isinstance(p, WebSearchEvidenceProvider) for p in providers)


def test_default_providers_local_only_without_tavily_key(session, monkeypatch):
    from step2quant.research.providers.web_search import WebSearchEvidenceProvider

    class _Settings:
        tavily_api_key = ""
        fmp_api_key = ""

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    providers = generator._default_providers(report, session)
    assert not any(isinstance(p, WebSearchEvidenceProvider) for p in providers)


def test_default_providers_includes_financial_metrics_when_fmp_key_and_ticker(session, monkeypatch):
    from step2quant.research.providers.financial_metrics import FinancialMetricsProvider

    class _Settings:
        tavily_api_key = ""
        fmp_api_key = "fmp-x"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    providers = generator._default_providers(report, session)
    assert any(isinstance(p, FinancialMetricsProvider) for p in providers)


def test_default_providers_skips_financial_metrics_without_ticker(session, monkeypatch):
    from step2quant.research.providers.financial_metrics import FinancialMetricsProvider

    class _Settings:
        tavily_api_key = ""
        fmp_api_key = "fmp-x"

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Some Co",
        ticker=None, market=None, title=None, brief={},
    )
    providers = generator._default_providers(report, session)
    assert not any(isinstance(p, FinancialMetricsProvider) for p in providers)


def test_default_ai_client_is_real_when_configured(monkeypatch):
    class _Settings:
        class ai:
            enabled = True
            api_key = "k"
            model = "gpt-x"
            base_url = "https://api.example.com/v1"
            api_style = "chat_completions"
            timeout = 300.0

    monkeypatch.setattr(generator, "load_settings", lambda: _Settings())
    client = generator._default_ai_client()
    assert isinstance(client, ResearchLLMClient)
    assert client.model == "gpt-x"
    assert client.timeout == 300.0

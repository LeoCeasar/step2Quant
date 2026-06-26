from datetime import UTC, datetime

from step2quant.core.models import Article, ArticleAnalysis, Source
from step2quant.research import repository
from step2quant.research.ai import FakeAIClient
from step2quant.research.generator import generate_report


def _seed_local_news(session, *, subject_name="Tencent", ticker="0700"):
    source = Source(slug="news", name="News", adapter="rss")
    session.add(source)
    session.flush()
    article = Article(
        source_id=source.id,
        external_id="seed-news",
        url="https://example.com/seed-news",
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


def test_sentiment_stage_populates_structured(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id, now=datetime(2026, 1, 15, tzinfo=UTC))
    sentiment = result.structured.get("sentiment")
    assert sentiment is not None
    assert sentiment["sentiment_label"] in {"positive", "neutral", "negative"}
    assert "expires_at" in sentiment


def test_sentiment_expires_at_is_window_end_plus_window_days(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id, now=datetime(2026, 1, 1, tzinfo=UTC))
    assert result.structured["sentiment"]["expires_at"].startswith("2026-01-31")


def test_generate_report_accepts_injected_now(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    fixed = datetime(2026, 1, 1, tzinfo=UTC)

    result = generate_report(session, report.id, now=fixed)

    assert result.status == "ready"
    assert result.generated_at == fixed
    assert result.body_md


def test_agent_stage_writes_agent_runs(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert result.agent_runs
    assert all(run.status in {"completed", "failed"} for run in result.agent_runs)
    completed = [r for r in result.agent_runs if r.status == "completed"]
    assert completed and all(r.completed_at is not None for r in completed)


def test_valuation_stage_populates_structured(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    valuation = result.structured.get("valuation")
    assert valuation is not None
    assert valuation["status"] == "ready"
    assert len(valuation["three_scenario"]) == 3
    assert valuation["comps"][0]["source_url"].startswith("https://")


def test_valuation_stage_calculates_probability_weighted_upside(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "financial_valuation": {
            "content_md": "v",
            "eps": "5.00",
            "current_price": "100",
            "scenarios": [
                {"name": "bear", "growth_rate": "0", "exit_pe": "10", "years": 1,
                 "probability": "0.2"},
                {"name": "base", "growth_rate": "0", "exit_pe": "20", "years": 1,
                 "probability": "0.5"},
                {"name": "bull", "growth_rate": "0", "exit_pe": "30", "years": 1,
                 "probability": "0.3"},
            ],
        }
    })

    result = generate_report(session, report.id, ai_client=client)

    valuation = result.structured["valuation"]
    assert valuation["weighted_target_price"] == "105.00"
    assert valuation["expected_upside_pct"] == "5.00"
    assert valuation["three_scenario"][1]["probability"] == "0.5"


def test_pipeline_writes_catalyst_risk_and_macro_structured_sections(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "catalyst_analyst": {
            "content_md": "c",
            "catalysts": [
                {"event": "Q2 earnings", "expected_date": "2026-08",
                 "direction": "positive", "impact": "high", "probability": 0.6,
                 "evidence_ids": []}
            ],
            "risk_matrix": [
                {"risk": "regulatory pressure", "impact": "high", "probability": 0.4,
                 "mitigation": "track policy updates"}
            ],
        },
        "macro_policy": {
            "content_md": "m",
            "macro_policy": {
                "rate_environment": "easing",
                "liquidity": "improving",
                "policy_risk": "medium",
                "summary": "降息周期改善风险偏好。",
            },
        },
    })

    result = generate_report(session, report.id, ai_client=client)

    assert result.structured["catalysts"][0]["event"] == "Q2 earnings"
    assert result.structured["risk_matrix"][0]["risk"] == "regulatory pressure"
    assert result.structured["macro_policy"]["rate_environment"] == "easing"
    assert "催化剂时间表" in result.body_md
    assert "宏观与政策环境" in result.body_md


def test_pipeline_writes_technical_analysis_section(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "technical_analysis": {
            "content_md": "t",
            "technical_analysis": {
                "status": "ready",
                "trend": "uptrend",
                "support_level": "95",
                "resistance_level": "120",
                "stop_loss": "90",
                "summary": "价格站上均线，回撤到支撑区更有性价比。",
            },
        },
    })

    result = generate_report(session, report.id, ai_client=client)

    technical = result.structured["technical_analysis"]
    assert technical["trend"] == "uptrend"
    assert technical["stop_loss"] == "90"
    assert "技术面与入场区间" in result.body_md


def test_crypto_asset_deep_dive_writes_crypto_structured_context(session):
    report = repository.create_report(
        session, report_type="crypto_asset_deep_dive", subject_name="Ethereum",
        ticker="ETH", market="CRYPTO", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "crypto_protocol": {
            "content_md": "p",
            "crypto_protocol": {
                "status": "ready",
                "network": "Ethereum",
                "product": "smart contract settlement layer",
                "revenue_model": "transaction fees and MEV-adjacent activity",
                "competitive_position": "leading developer ecosystem",
                "summary": "L1 结算层需求仍是核心变量。",
            },
        },
        "tokenomics": {
            "content_md": "t",
            "tokenomics": {
                "status": "ready",
                "supply_model": "issuance minus burn",
                "utility": "gas, staking, collateral",
                "unlock_schedule": "no large linear unlock disclosed",
                "holder_concentration": "medium",
                "summary": "费用销毁和质押参与率共同影响供需。",
            },
        },
        "onchain_flow": {
            "content_md": "o",
            "onchain_flow": {
                "status": "insufficient_data",
                "tvl": None,
                "active_addresses": None,
                "exchange_netflow": None,
                "summary": "缺少链上 provider，不能确认 TVL 和交易所净流。",
            },
        },
    })

    result = generate_report(session, report.id, ai_client=client)

    crypto = result.structured["crypto"]
    assert crypto["protocol"]["network"] == "Ethereum"
    assert crypto["tokenomics"]["utility"] == "gas, staking, collateral"
    assert crypto["onchain"]["status"] == "insufficient_data"
    assert "链上与代币经济" in result.body_md
    assert "Ethereum" in result.body_md


def test_pipeline_prefers_brief_ohlcv_for_technical_analysis(session):
    bars = [
        {"date": f"2026-01-{(day % 28) + 1:02d}", "open": 80 + day,
         "high": 81 + day, "low": 79 + day, "close": 80 + day, "volume": 1000 + day}
        for day in range(60)
    ]
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={"ohlcv": bars},
    )
    session.commit()

    result = generate_report(session, report.id)

    technical = result.structured["technical_analysis"]
    assert technical["status"] == "ready"
    assert technical["trend"] == "uptrend"
    assert technical["support_level"] == "119.00"
    assert technical["stop_loss"] == "115.43"


def test_pipeline_uses_technical_provider_when_brief_ohlcv_absent(session):
    class Provider:
        def fetch_ohlcv(self, *, subject_name, ticker, market, limit=120):
            return [
                {"date": f"2026-01-{(day % 28) + 1:02d}", "open": 80 + day,
                 "high": 81 + day, "low": 79 + day, "close": 80 + day,
                 "volume": 1000 + day}
                for day in range(60)
            ]

    from step2quant.research.pipeline import PipelineContext, run_pipeline
    from step2quant.research.workflows import get_workflow

    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    ctx = PipelineContext(
        s=session,
        report=report,
        workflow=get_workflow("company_deep_dive"),
        ai_client=FakeAIClient(),
        providers=[],
        now=datetime(2026, 1, 1, tzinfo=UTC),
        technical_provider=Provider(),
    )

    run_pipeline(ctx)

    assert report.structured["technical_analysis"]["status"] == "ready"
    assert report.structured["technical_analysis"]["support_level"] == "119.00"


def test_valuation_blocked_when_eps_missing(session):
    from step2quant.research.ai import FakeAIClient
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "financial_valuation": {"content_md": "v", "scenarios": []}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.structured["valuation"]["status"] == "blocked"


def test_xlsx_export_contains_real_valuation(session, tmp_path):
    from openpyxl import load_workbook

    from step2quant.research.exporter import export_report
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    generate_report(session, report.id)
    export = export_report(session, report.id, "xlsx", output_dir=tmp_path)
    wb = load_workbook(export.file_path)
    assert wb["Three Scenario"]["A2"].value == "bear"


def test_report_writer_buy_conclusion_yields_buy(session):
    _seed_local_news(session)
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "report_writer": {"content_md": "结论：买入", "conclusion": "buy", "confidence": "high"}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.recommendation == "buy"


def test_low_confidence_buy_is_audited_fail(session):
    _seed_local_news(session)
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "report_writer": {"content_md": "结论：买入", "conclusion": "buy", "confidence": "low"}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert any(a.checks.get("low_confidence_buy") and a.status == "fail" for a in result.audits)


def test_management_report_audits_missing_governance(session):
    report = repository.create_report(
        session, report_type="management_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert result.structured.get("specialist", {}).get("manager_scope") == "company_level"
    assert any(a.checks.get("missing_governance_evidence") for a in result.audits)


def test_private_company_sets_recommendation_and_grade(session):
    report = repository.create_report(
        session, report_type="private_company_research", subject_name="AcmePrivate",
        ticker=None, market=None, title=None, brief={"has_financials": False},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["information_richness_grade"] == "C"
    assert result.recommendation == "insufficient_data"


def test_quality_screen_report_produces_ranked_table(session):
    report = repository.create_report(
        session, report_type="quality_screen", subject_name="ScreenCo",
        ticker="SCO", market="US", title=None,
        brief={"companies": [
            {"name": "A", "ticker": "A", "metrics": {"roe": 0.2, "debt_to_equity": 0.3},
             "evidence_by_metric": {"fcf": ["e1"]}},
            {"name": "B", "ticker": "B", "metrics": {"roe": 0.05, "debt_to_equity": 2.0},
             "evidence_by_metric": {}},
        ]},
    )
    session.commit()
    result = generate_report(session, report.id)
    screen = result.structured["specialist"]["screen"]
    assert [row["name"] for row in screen] == ["A", "B"]  # ranked by score desc
    assert screen[1]["status"] == "gray"


def test_portfolio_review_builds_exposure_tables(session):
    report = repository.create_report(
        session, report_type="portfolio_review", subject_name="My Book",
        ticker=None, market=None, title=None,
        brief={"holdings": [
            {"ticker": "AAA", "weight": 0.5, "country": "US", "sector": "Tech"},
            {"ticker": "BBB", "weight": 0.3, "country": "CN", "sector": "Tech"},
            {"ticker": "CCC", "weight": 0.2, "country": "US", "sector": "Energy"},
        ]},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["top_weight"] == 0.5
    assert spec["sector_exposure"]["Tech"] == 0.8
    assert spec["cash_buffer_review"] == "report_only"


def test_thesis_tracker_renders_status(session):
    report = repository.create_report(
        session, report_type="thesis_tracker", subject_name="Tencent",
        ticker="0700", market="HK", title=None,
        brief={"original_thesis": "moat widening", "kill_criteria": ["ad revenue -20%"],
               "key_assumptions": ["games stable"], "status": "intact",
               "evidence_updates": ["Q1 beat"]},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["status"] == "intact"
    assert spec["kill_criteria"] == ["ad revenue -20%"]


def test_thesis_tracker_missing_kill_criteria_audits_fail(session):
    report = repository.create_report(
        session, report_type="thesis_tracker", subject_name="Tencent",
        ticker="0700", market="HK", title=None,
        brief={"original_thesis": "moat", "kill_criteria": []},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert any(a.checks.get("specialist_validation_failed") for a in result.audits)


def test_company_report_body_includes_real_sentiment(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert "情绪标签" in result.body_md
    assert "目标价" in result.body_md


def test_naive_sentiment_observed_at_does_not_crash_pipeline(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "market_sentiment": {
            "content_md": "s",
            "sentiment_evidence": [
                {"source_type": "news_search", "title": "n", "tone": "positive",
                 "score": 0.4, "observed_at": "2026-06-20T00:00:00", "claim": "c"}
            ],
        }
    })
    result = generate_report(session, report.id, now=datetime(2026, 6, 25, tzinfo=UTC),
                             ai_client=client)
    assert result.status == "ready"
    assert "sentiment" not in result.structured
    assert any(a.checks.get("pipeline_warning") for a in result.audits)


def test_scalar_missing_data_does_not_crash_recommendation(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "report_writer": {"content_md": "w", "conclusion": "watch",
                          "confidence": "bogus", "missing_data": 5}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.status == "ready"
    assert result.confidence in {"low", "medium", "high"}


def test_nan_eps_blocks_valuation(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "financial_valuation": {"content_md": "v", "eps": "nan",
                                "scenarios": [
                                    {"name": "base", "growth_rate": "0.1",
                                     "exit_pe": "15", "years": 3}
                                ]}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.structured["valuation"]["status"] == "blocked"


def test_quality_screen_body_includes_ranked_rows(session):
    report = repository.create_report(
        session, report_type="quality_screen", subject_name="ScreenCo",
        ticker="SCO", market="US", title=None,
        brief={"companies": [
            {"name": "Alpha", "ticker": "A", "metrics": {"roe": 0.2, "debt_to_equity": 0.3},
             "evidence_by_metric": {"fcf": ["e1"]}},
        ]},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert "Alpha" in result.body_md


def test_management_body_includes_manager_scope(session):
    report = repository.create_report(
        session, report_type="management_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert "company_level" in result.body_md


def test_failed_report_records_error(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "evidence_analyst": {"content_md": "e", "claims": [
            {"claim_type": "fact", "text": "t", "evidence_ids": ["does-not-exist"]}
        ]}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.status == "failed"
    assert result.error


def test_regenerate_does_not_duplicate_or_leak(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    # Run 1: full pipeline with default FakeAIClient (sentiment runs normally).
    result1 = generate_report(session, report.id, now=datetime(2026, 1, 15, tzinfo=UTC))
    session.commit()
    count_outputs = len(result1.agent_outputs)
    count_evidence = len(result1.evidence_items)
    count_runs = len(result1.agent_runs)
    assert result1.structured.get("sentiment") is not None, "Run 1 must produce sentiment"

    # Run 2: inject a FakeAIClient that returns empty sentiment_evidence, so
    # sentiment_stage early-returns and must NOT leave the run-1 "sentiment" key behind.
    client2 = FakeAIClient(
        responses={"market_sentiment": {"content_md": "x", "sentiment_evidence": []}}
    )
    result2 = generate_report(
        session, report.id, now=datetime(2026, 1, 15, tzinfo=UTC), ai_client=client2
    )
    session.commit()

    # No duplicate rows.
    assert len(result2.agent_outputs) == count_outputs
    assert len(result2.evidence_items) == count_evidence
    assert len(result2.agent_runs) == count_runs

    # Stale "sentiment" key from run 1 must be gone.
    assert "sentiment" not in result2.structured

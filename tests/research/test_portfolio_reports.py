import pytest

from step2quant.research.portfolio_reports import (
    PortfolioHolding,
    ThesisRecord,
    build_portfolio_review,
    build_thesis_tracker,
)
from step2quant.research.templates import render_report_template
from step2quant.research.workflows import get_workflow


def test_portfolio_review_computes_concentration_from_weights():
    review = build_portfolio_review(
        [
            PortfolioHolding(ticker="0700", weight=0.35, country="CN", sector="Internet"),
            PortfolioHolding(ticker="AAPL", weight=0.25, country="US", sector="Technology"),
            PortfolioHolding(ticker="MSFT", weight=0.10, country="US", sector="Technology"),
        ]
    )

    assert review["top_weight"] == 0.35
    assert review["top_three_weight"] == 0.70


def test_country_and_sector_exposure_uses_user_input():
    review = build_portfolio_review(
        [
            PortfolioHolding(ticker="0700", weight=0.35, country="CN", sector="Internet"),
            PortfolioHolding(ticker="AAPL", weight=0.25, country="US", sector="Technology"),
        ]
    )

    assert review["country_exposure"] == {"CN": 0.35, "US": 0.25}
    assert review["sector_exposure"] == {"Internet": 0.35, "Technology": 0.25}


def test_thesis_tracker_requires_kill_criteria():
    with pytest.raises(ValueError, match="kill criteria"):
        build_thesis_tracker(
            ThesisRecord(
                subject_name="Tencent",
                original_thesis="微信生态稳定。",
                key_assumptions=["广告恢复"],
                kill_criteria=[],
                status="intact",
                evidence_updates=[],
            )
        )


def test_broken_thesis_cannot_produce_buy_without_explicit_override():
    with pytest.raises(ValueError, match="broken thesis cannot recommend buy"):
        build_thesis_tracker(
            ThesisRecord(
                subject_name="Tencent",
                original_thesis="微信生态稳定。",
                key_assumptions=["广告恢复"],
                kill_criteria=["利润率持续下滑"],
                status="broken",
                evidence_updates=["利润率下滑"],
                recommendation="buy",
            )
        )


def test_portfolio_report_does_not_create_trade_or_position_sizing_instructions():
    review = build_portfolio_review(
        [PortfolioHolding(ticker="0700", weight=0.35, country="CN", sector="Internet")]
    )

    assert "orders" not in review
    assert "position_sizing" not in review
    markdown = render_report_template(
        "portfolio_review",
        {"title": "组合审视", "exposure_rows": "| CN | 35% |"},
    )
    assert "交易指令" not in markdown


def test_portfolio_and_thesis_workflows_are_registered():
    assert get_workflow("portfolio_review").template_key == "portfolio_review"
    assert get_workflow("thesis_tracker").template_key == "thesis_tracker"

import pytest

from step2quant.research.workflows import (
    get_workflow,
    validate_report_brief,
    workflow_options,
)


def test_workflow_presets_define_template_providers_agents_and_audits():
    workflow = get_workflow("company_deep_dive")

    assert workflow.template_key == "company_deep_dive"
    assert "web_search" in workflow.provider_capabilities
    assert "business_quality" in workflow.agent_keys
    assert "evidence_coverage" in workflow.audit_checks


def test_all_report_types_are_available_as_workflow_options():
    assert set(workflow_options()) == {
        "company_deep_dive",
        "earnings_update",
        "industry_funnel",
        "ic_memo",
        "price_move",
        "management_deep_dive",
        "private_company_research",
        "quality_screen",
        "portfolio_review",
        "thesis_tracker",
    }


def test_earnings_update_requires_reporting_period():
    with pytest.raises(ValueError, match="reporting_period"):
        validate_report_brief("earnings_update", {})


def test_industry_funnel_requires_industry_or_theme():
    with pytest.raises(ValueError, match="industry_or_theme"):
        validate_report_brief("industry_funnel", {})


def test_ic_memo_requires_decision_under_review():
    with pytest.raises(ValueError, match="decision_under_review"):
        validate_report_brief("ic_memo", {})


def test_price_move_requires_event_date_or_price_move_context():
    with pytest.raises(ValueError, match="event_date or price_move_context"):
        validate_report_brief("price_move", {})

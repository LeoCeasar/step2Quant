import pytest

from step2quant.research.templates import render_report_template
from step2quant.research.workflows import get_workflow
from step2quant.research.workflows_private_company import (
    ComparableCompanyEvidence,
    PrivateCompanyClaim,
    build_private_company_context,
    validate_private_company_claims,
)


def test_private_company_report_can_be_generated_without_ticker():
    context = build_private_company_context(
        company_name="OpenAI",
        ticker=None,
        claims=[],
        comparables=[],
        has_financials=False,
    )

    assert context["ticker"] is None
    assert context["recommendation"] in {"insufficient_data", "watch"}
    markdown = render_report_template("private_company_research", context)
    assert "信息丰富度评级" in markdown


def test_missing_financials_produces_low_confidence_not_failure():
    context = build_private_company_context(
        company_name="PrivateCo",
        ticker=None,
        claims=[],
        comparables=[],
        has_financials=False,
    )

    assert context["confidence"] == "low"
    assert context["information_richness_grade"] == "C"


def test_inferred_tam_revenue_and_valuation_must_be_marked_assumption():
    with pytest.raises(ValueError, match="must be marked as assumption"):
        validate_private_company_claims(
            [
                PrivateCompanyClaim(
                    claim_type="valuation",
                    text="Company is worth 100B.",
                    label="estimate",
                    source_url="https://example.com/news",
                )
            ]
        )


def test_comparable_company_evidence_requires_source_urls():
    with pytest.raises(ValueError, match="source_url is required"):
        build_private_company_context(
            company_name="PrivateCo",
            ticker=None,
            claims=[],
            comparables=[
                ComparableCompanyEvidence(
                    company_name="PeerCo",
                    ticker="PEER",
                    source_url="",
                )
            ],
            has_financials=True,
        )


def test_private_company_workflow_is_registered():
    workflow = get_workflow("private_company_research")

    assert workflow.template_key == "private_company_research"
    assert "web_search" in workflow.provider_capabilities

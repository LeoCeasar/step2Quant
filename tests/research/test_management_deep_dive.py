from step2quant.research.templates import render_report_template
from step2quant.research.workflows import get_workflow
from step2quant.research.workflows_management import (
    ManagementClaim,
    ManagementEvidence,
    audit_management_claims,
    build_management_context,
)


def test_missing_manager_name_still_builds_company_level_management_report():
    context = build_management_context(
        company_name="Tencent",
        manager_name=None,
        evidence=[],
        claims=[],
    )

    assert context["manager_scope"] == "company_level"
    markdown = render_report_template("management_deep_dive", context)
    assert "Tencent 管理层深度报告" in markdown
    assert "接班风险" in markdown


def test_missing_official_governance_evidence_creates_audit_warning():
    audits = audit_management_claims(
        evidence=[
            ManagementEvidence(
                id="news-1",
                source_type="independent_profile",
                title="CEO profile",
                url="https://example.com/profile",
            )
        ],
        claims=[],
    )

    assert any(
        audit.status == "warn" and audit.checks["missing_governance_evidence"]
        for audit in audits
    )


def test_ownership_and_compensation_claims_require_evidence_ids():
    audits = audit_management_claims(
        evidence=[
            ManagementEvidence(
                id="proxy-1",
                source_type="official_governance",
                title="Proxy filing",
                url="https://example.com/proxy",
            )
        ],
        claims=[
            ManagementClaim(
                claim_type="insider_ownership",
                text="Founder owns meaningful equity.",
                evidence_ids=[],
            ),
            ManagementClaim(
                claim_type="compensation",
                text="Pay is aligned with long-term results.",
                evidence_ids=[],
            ),
        ],
    )

    assert [audit.status for audit in audits] == ["fail", "fail"]


def test_capital_allocation_score_requires_historical_decision_evidence():
    audits = audit_management_claims(
        evidence=[
            ManagementEvidence(
                id="proxy-1",
                source_type="official_governance",
                title="Proxy filing",
                url="https://example.com/proxy",
            )
        ],
        claims=[
            ManagementClaim(
                claim_type="capital_allocation_score",
                text="Capital allocation score is 8/10.",
                evidence_ids=["proxy-1"],
            )
        ],
    )

    assert any(
        audit.status == "fail" and audit.checks["missing_historical_decision_evidence"]
        for audit in audits
    )


def test_management_deep_dive_workflow_is_registered():
    workflow = get_workflow("management_deep_dive")

    assert workflow.template_key == "management_deep_dive"
    assert "management_quality" in workflow.agent_keys

from __future__ import annotations

from dataclasses import dataclass

from step2quant.research.agents import AGENT_REGISTRY


@dataclass(frozen=True)
class ResearchWorkflow:
    key: str
    template_key: str
    provider_capabilities: tuple[str, ...]
    agent_keys: tuple[str, ...]
    audit_checks: tuple[str, ...]
    required_brief_fields: tuple[str, ...] = ()
    required_any_brief_fields: tuple[str, ...] = ()


CRYPTO_AGENT_KEYS = ("crypto_protocol", "tokenomics", "onchain_flow")
DEFAULT_AGENT_KEYS = tuple(key for key in AGENT_REGISTRY if key not in CRYPTO_AGENT_KEYS)

WORKFLOWS: dict[str, ResearchWorkflow] = {
    "company_deep_dive": ResearchWorkflow(
        key="company_deep_dive",
        template_key="company_deep_dive",
        provider_capabilities=(
            "filings",
            "investor_relations",
            "financial_data",
            "web_search",
            "sentiment",
        ),
        agent_keys=DEFAULT_AGENT_KEYS,
        audit_checks=("evidence_coverage", "claim_citations", "recommendation_consistency"),
    ),
    "earnings_update": ResearchWorkflow(
        key="earnings_update",
        template_key="earnings_update",
        provider_capabilities=(
            "filings",
            "investor_relations",
            "financial_data",
            "web_search",
            "sentiment",
        ),
        agent_keys=DEFAULT_AGENT_KEYS,
        audit_checks=("earnings_evidence", "sentiment_freshness", "thesis_impact"),
        required_brief_fields=("reporting_period",),
    ),
    "industry_funnel": ResearchWorkflow(
        key="industry_funnel",
        template_key="industry_funnel",
        provider_capabilities=("financial_data", "web_search", "sentiment"),
        agent_keys=DEFAULT_AGENT_KEYS,
        audit_checks=("universe_coverage", "screening_sources"),
        required_brief_fields=("industry_or_theme",),
    ),
    "ic_memo": ResearchWorkflow(
        key="ic_memo",
        template_key="ic_memo",
        provider_capabilities=(
            "filings",
            "investor_relations",
            "financial_data",
            "web_search",
            "sentiment",
        ),
        agent_keys=DEFAULT_AGENT_KEYS,
        audit_checks=("decision_evidence", "kill_criteria", "recommendation_consistency"),
        required_brief_fields=("decision_under_review",),
    ),
    "price_move": ResearchWorkflow(
        key="price_move",
        template_key="price_move",
        provider_capabilities=("web_search", "sentiment", "financial_data"),
        agent_keys=DEFAULT_AGENT_KEYS,
        audit_checks=("event_evidence", "sentiment_freshness", "fundamental_impact"),
        required_any_brief_fields=("event_date", "price_move_context"),
    ),
    "management_deep_dive": ResearchWorkflow(
        key="management_deep_dive",
        template_key="management_deep_dive",
        provider_capabilities=(
            "filings",
            "investor_relations",
            "web_search",
            "sentiment",
        ),
        agent_keys=(
            "evidence_analyst",
            "management_quality",
            "risk_red_team",
            "buffett_persona",
            "munger_persona",
            "report_writer",
            "report_auditor",
        ),
        audit_checks=(
            "governance_evidence",
            "management_claim_citations",
            "succession_risk",
        ),
    ),
    "private_company_research": ResearchWorkflow(
        key="private_company_research",
        template_key="private_company_research",
        provider_capabilities=("web_search", "financial_data", "sentiment"),
        agent_keys=(
            "evidence_analyst",
            "business_quality",
            "financial_valuation",
            "risk_red_team",
            "report_writer",
            "report_auditor",
        ),
        audit_checks=("information_scarcity", "assumption_labels", "comparable_sources"),
    ),
    "quality_screen": ResearchWorkflow(
        key="quality_screen",
        template_key="quality_screen",
        provider_capabilities=("financial_data", "web_search"),
        agent_keys=(
            "evidence_analyst",
            "business_quality",
            "financial_valuation",
            "risk_red_team",
            "report_writer",
            "report_auditor",
        ),
        audit_checks=("quality_evidence", "checklist_sources", "red_flags"),
        required_any_brief_fields=("companies", "subject_name"),
    ),
    "portfolio_review": ResearchWorkflow(
        key="portfolio_review",
        template_key="portfolio_review",
        provider_capabilities=("local_context", "financial_data", "web_search"),
        agent_keys=("evidence_analyst", "risk_red_team", "report_writer", "report_auditor"),
        audit_checks=("portfolio_concentration", "exposure_sources", "no_trade_instructions"),
        required_brief_fields=("holdings",),
    ),
    "thesis_tracker": ResearchWorkflow(
        key="thesis_tracker",
        template_key="thesis_tracker",
        provider_capabilities=("local_context", "web_search", "sentiment"),
        agent_keys=("evidence_analyst", "risk_red_team", "report_writer", "report_auditor"),
        audit_checks=("kill_criteria", "thesis_status", "evidence_updates"),
        required_brief_fields=("original_thesis", "kill_criteria"),
    ),
    "crypto_asset_deep_dive": ResearchWorkflow(
        key="crypto_asset_deep_dive",
        template_key="crypto_asset_deep_dive",
        provider_capabilities=(
            "web_search",
            "financial_data",
            "sentiment",
            "crypto_market_data",
            "onchain",
        ),
        agent_keys=(
            "evidence_analyst",
            "crypto_protocol",
            "tokenomics",
            "onchain_flow",
            "technical_analysis",
            "market_sentiment",
            "catalyst_analyst",
            "risk_red_team",
            "report_writer",
            "report_auditor",
        ),
        audit_checks=(
            "crypto_data_coverage",
            "tokenomics_sources",
            "onchain_sources",
            "sentiment_freshness",
            "recommendation_consistency",
        ),
    ),
}


def workflow_options() -> list[str]:
    return list(WORKFLOWS)


def get_workflow(report_type: str) -> ResearchWorkflow:
    try:
        return WORKFLOWS[report_type]
    except KeyError:
        raise ValueError(f"unknown research report type: {report_type}") from None


def validate_report_brief(report_type: str, brief: dict) -> None:
    workflow = get_workflow(report_type)
    missing = [
        field for field in workflow.required_brief_fields if not brief.get(field)
    ]
    if missing:
        raise ValueError(f"missing required brief field: {', '.join(missing)}")

    if workflow.required_any_brief_fields and not any(
        brief.get(field) for field in workflow.required_any_brief_fields
    ):
        raise ValueError(
            "missing required brief field: "
            + " or ".join(workflow.required_any_brief_fields)
        )

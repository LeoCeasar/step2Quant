from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from step2quant.core.models import ResearchAudit, ResearchReport


def build_report_audits(report: ResearchReport, *, now: datetime) -> list[ResearchAudit]:
    audits: list[ResearchAudit] = []
    source_types = {item.source_type for item in report.evidence_items}

    if "official_filing" not in source_types:
        audits.append(
            ResearchAudit(
                status="warn",
                checks={"missing_official_evidence": True},
                notes="No official filing evidence is attached to this report.",
            )
        )

    for item in report.evidence_items:
        if item.metric_name and not item.url:
            audits.append(
                ResearchAudit(
                    status="fail",
                    checks={"uncited_metric": True, "metric_name": item.metric_name},
                    notes=f"Metric {item.metric_name} has no source URL.",
                )
            )

    for output in report.agent_outputs:
        for claim in output.structured.get("claims", []):
            if claim.get("claim_type") == "assumption":
                continue
            if not claim.get("evidence_ids"):
                audits.append(
                    ResearchAudit(
                        status="warn",
                        checks={"uncited_agent_claim": True, "agent_key": output.agent_key},
                        notes=f"{output.agent_key} claim has no evidence citation.",
                    )
                )

    sentiment = report.structured.get("sentiment", {})
    expires_at = sentiment.get("expires_at")
    if expires_at and datetime.fromisoformat(expires_at) < now:
        audits.append(
            ResearchAudit(
                status="warn",
                checks={"sentiment_expired": True},
                notes="Market sentiment window has expired.",
            )
        )

    valuation = report.structured.get("valuation", {})
    if report.recommendation == "buy" and valuation.get("status") == "blocked":
        audits.append(
            ResearchAudit(
                status="fail",
                checks={"valuation_blocked_buy": True},
                notes="Recommendation cannot be buy while valuation evidence is blocked.",
            )
        )

    if report.recommendation == "buy" and report.confidence == "low":
        audits.append(
            ResearchAudit(
                status="fail",
                checks={"low_confidence_buy": True},
                notes="Recommendation cannot be buy with low confidence.",
            )
        )

    return audits


def _check_sentiment_freshness(report: ResearchReport, now: datetime) -> list[ResearchAudit]:
    sentiment = report.structured.get("sentiment", {})
    expires_at = sentiment.get("expires_at")
    if expires_at and datetime.fromisoformat(expires_at) < now:
        return [ResearchAudit(status="warn", checks={"sentiment_expired": True},
                              notes="Market sentiment window has expired.")]
    return []


def _check_earnings_evidence(report: ResearchReport, now: datetime) -> list[ResearchAudit]:
    if not any(item.source_type in {"official_filing", "investor_relations"}
               for item in report.evidence_items):
        return [ResearchAudit(status="warn", checks={"missing_earnings_evidence": True},
                              notes="Earnings report lacks filing/IR evidence.")]
    return []


AUDIT_CHECK_REGISTRY: dict[str, Callable[[ResearchReport, datetime], list[ResearchAudit]]] = {
    "sentiment_freshness": _check_sentiment_freshness,
    "earnings_evidence": _check_earnings_evidence,
}


def run_workflow_audit_checks(
    report: ResearchReport, audit_check_names, *, now: datetime
) -> list[ResearchAudit]:
    audits: list[ResearchAudit] = []
    seen: set[str] = set()
    for name in audit_check_names:
        check = AUDIT_CHECK_REGISTRY.get(name)
        if check is None:
            continue
        for audit in check(report, now):
            signature = repr(sorted(audit.checks.items()))
            if signature in seen:
                continue
            seen.add(signature)
            audits.append(audit)
    return audits

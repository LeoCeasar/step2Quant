from __future__ import annotations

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

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import (
    ResearchAgentOutput,
    ResearchAudit,
    ResearchEvidence,
    ResearchReport,
)
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import FakeAIClient, ResearchAIClient, run_structured_agent
from step2quant.research.audit import build_report_audits
from step2quant.research.evidence import (
    EvidenceCandidate,
    EvidenceProvider,
    FakeEvidenceProvider,
    collect_external_evidence,
)
from step2quant.research.repository import get_report
from step2quant.research.templates import (
    TEMPLATE_NAMES,
    audit_required_sections,
    render_report_template,
)
from step2quant.research.workflows import get_workflow


def _recommendation_from_evidence(evidence: list[EvidenceCandidate]) -> tuple[str, str]:
    if not evidence:
        return "insufficient_data", "low"
    if len(evidence) < 3:
        return "watch", "medium"
    return "watch", "medium"


def _assemble_markdown(report: ResearchReport, evidence: list[EvidenceCandidate]) -> str:
    evidence_rows = "\n".join(
        f"| {idx + 1} | {item.title} | {item.claim} | {item.confidence} |"
        for idx, item in enumerate(evidence)
    ) or "| - | 暂无外部证据 | 需要补充财报、公告、数据源和行业资料 | low |"

    agent_rows = "\n".join(
        f"| {output.agent_key} | {output.source_project} | "
        f"{output.conclusion or '-'} | {output.confidence} |"
        for output in report.agent_outputs
    )

    workflow = get_workflow(report.report_type)
    report_type = (
        workflow.template_key if workflow.template_key in TEMPLATE_NAMES else "company_deep_dive"
    )
    return render_report_template(
        report_type,
        {
            "title": report.title,
            "subject_name": report.subject_name,
            "ticker": report.ticker,
            "market": report.market,
            "recommendation": report.recommendation or "insufficient_data",
            "confidence": report.confidence or "low",
            "evidence_rows": evidence_rows,
            "agent_rows": agent_rows,
        },
    )


def generate_report(
    s: Session,
    report_id: UUID,
    *,
    user_notes: str | None = None,
    ai_client: ResearchAIClient | None = None,
    evidence_providers: list[EvidenceProvider] | None = None,
) -> ResearchReport:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")

    report.status = "generating"
    report.error = None
    s.flush()

    provider_warnings: list[str] = []
    providers = evidence_providers or [
        FakeEvidenceProvider(
            [
                EvidenceCandidate(
                    source_type="research_placeholder",
                    title=f"{report.subject_name} external research placeholder",
                    claim="真实实现应替换为 filings/search/financial-data/sentiment providers.",
                    confidence="low",
                )
            ]
        )
    ]
    evidence = collect_external_evidence(
        subject_name=report.subject_name,
        ticker=report.ticker,
        market=report.market,
        providers=providers,
        include_local_context=False,
        warnings=provider_warnings,
    )

    report.evidence_items.clear()
    for item in evidence:
        report.evidence_items.append(
            ResearchEvidence(
                source_type=item.source_type,
                article_id=item.article_id,
                cluster_id=item.cluster_id,
                card_id=item.card_id,
                event_id=item.event_id,
                title=item.title,
                url=item.url,
                published_at=item.published_at,
                retrieved_at=item.retrieved_at,
                claim=item.claim,
                confidence=item.confidence,
                metric_name=item.metric_name,
                metric_value=item.metric_value,
                metric_unit=item.metric_unit,
            )
        )
    s.flush()

    recommendation, confidence = _recommendation_from_evidence(evidence)
    report.recommendation = recommendation
    report.confidence = confidence

    report.agent_outputs.clear()
    client = ai_client or FakeAIClient()
    report_context = {
        "report_id": str(report.id),
        "report_type": report.report_type,
        "subject_name": report.subject_name,
        "ticker": report.ticker,
        "market": report.market,
        "recommendation": recommendation,
        "confidence": confidence,
        "user_notes": user_notes,
    }
    evidence_context = [
        {
            "id": str(item.id),
            "source_type": item.source_type,
            "title": item.title,
            "url": item.url,
            "claim": item.claim,
            "confidence": item.confidence,
        }
        for item in report.evidence_items
    ]
    valid_evidence_ids = {item["id"] for item in evidence_context}
    upstream_outputs: dict[str, dict] = {}
    failed_agents: list[str] = []
    workflow = get_workflow(report.report_type)
    for agent_key in workflow.agent_keys:
        spec = AGENT_REGISTRY[agent_key]
        result = run_structured_agent(
            agent=spec,
            client=client,
            report_context=report_context,
            evidence_context=evidence_context,
            upstream_outputs=upstream_outputs,
            valid_evidence_ids=valid_evidence_ids,
        )
        if result.failed:
            failed_agents.append(agent_key)
        report.agent_outputs.append(
            ResearchAgentOutput(
                agent_key=agent_key,
                role=spec.role,
                source_project=spec.source_project,
                conclusion=result.conclusion,
                score=result.score,
                confidence=result.confidence,
                content_md=result.content_md,
                structured=result.structured,
            )
        )
        upstream_outputs[agent_key] = {
            "conclusion": result.conclusion,
            "confidence": result.confidence,
            "content_md": result.content_md,
            "structured": result.structured,
        }

    report.audits.clear()
    report.audits.append(
        ResearchAudit(
            status="warn" if recommendation == "insufficient_data" else "pass",
            checks={
                "has_evidence": bool(evidence),
                "has_agent_outputs": True,
                "has_financial_model": False,
                "has_source_citations": bool(evidence),
            },
            notes="MVP audit: financial model is not implemented yet.",
        )
    )
    for agent_key in failed_agents:
        report.audits.append(
            ResearchAudit(
                status="warn",
                checks={"agent_failed": True, "agent_key": agent_key},
                notes=f"{agent_key} failed during structured AI generation.",
            )
        )
    for warning in provider_warnings:
        report.audits.append(
            ResearchAudit(
                status="warn",
                checks={"evidence_provider_failed": True},
                notes=warning,
            )
        )
    report.body_md = _assemble_markdown(report, evidence)
    workflow = get_workflow(report.report_type)
    audit_report_type = (
        workflow.template_key if workflow.template_key in TEMPLATE_NAMES else "company_deep_dive"
    )
    for warning in audit_required_sections(audit_report_type, report.body_md):
        report.audits.append(
            ResearchAudit(
                status="warn",
                checks={"missing_required_section": True},
                notes=warning,
            )
        )
    report.audits.extend(build_report_audits(report, now=datetime.now(UTC)))
    report.structured = {"user_notes": user_notes, "evidence_count": len(evidence)}
    report.status = "ready"
    report.generated_at = datetime.now(UTC)
    return report

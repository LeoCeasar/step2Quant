from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from step2quant.core.models import (
    ResearchAgentOutput,
    ResearchAudit,
    ResearchEvidence,
    ResearchReport,
)
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import ResearchAIClient, run_structured_agent
from step2quant.research.audit import build_report_audits, run_workflow_audit_checks
from step2quant.research.evidence import (
    EvidenceCandidate,
    EvidenceProvider,
    collect_external_evidence,
)
from step2quant.research.orchestrator import (
    AgentExecutionResult,
    run_agent_orchestration,
    runs_by_key,
)
from step2quant.research.portfolio_reports import (
    PortfolioHolding,
    ThesisRecord,
    build_portfolio_review,
    build_thesis_tracker,
)
from step2quant.research.quality_screen import (
    CompanyQualityInput,
    rank_quality_screen,
)
from step2quant.research.render_sections import (
    render_catalyst_section,
    render_crypto_section,
    render_macro_policy_section,
    render_risk_matrix_section,
    render_sentiment_section,
    render_specialist_context,
    render_technical_section,
    render_valuation_section,
)
from step2quant.research.sentiment import (
    SentimentEvidence,
    SentimentSummary,
    analyze_sentiment,
    apply_sentiment_to_recommendation,
)
from step2quant.research.technical import TechnicalBarsProvider, analyze_technical_bars
from step2quant.research.templates import (
    TEMPLATE_NAMES,
    audit_required_sections,
    render_report_template,
)
from step2quant.research.valuation import (
    ComparablePeer,
    ScenarioAssumption,
    ScenarioValuation,
    build_reverse_dcf,
    calculate_three_scenario_valuation,
    calculate_weighted_target,
    validate_comps,
)
from step2quant.research.workflows import ResearchWorkflow
from step2quant.research.workflows_management import (
    ManagementClaim,
    ManagementEvidence,
    audit_management_claims,
    build_management_context,
)
from step2quant.research.workflows_private_company import (
    ComparableCompanyEvidence,
    PrivateCompanyClaim,
    build_private_company_context,
)


@dataclass
class PipelineContext:
    s: Session
    report: ResearchReport
    workflow: ResearchWorkflow
    ai_client: ResearchAIClient
    providers: list[EvidenceProvider]
    now: datetime
    technical_provider: TechnicalBarsProvider | None = None
    user_notes: str | None = None
    evidence: list[EvidenceCandidate] = field(default_factory=list)
    report_context: dict = field(default_factory=dict)
    evidence_context: list[dict] = field(default_factory=list)
    valid_evidence_ids: set[str] = field(default_factory=set)
    upstream_outputs: dict[str, dict] = field(default_factory=dict)
    failed_agents: list[str] = field(default_factory=list)
    specialist_recommendation: tuple[str, str] | None = None
    specialist_audits: list[ResearchAudit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    concurrent: bool = False
    commit_progress: bool = False


def _template_key(workflow: ResearchWorkflow) -> str:
    return workflow.template_key if workflow.template_key in TEMPLATE_NAMES else "company_deep_dive"


def evidence_stage(ctx: PipelineContext) -> None:
    report = ctx.report
    ctx.evidence = collect_external_evidence(
        subject_name=report.subject_name,
        ticker=report.ticker,
        market=report.market,
        providers=ctx.providers,
        include_local_context=False,
        warnings=ctx.warnings,
    )
    report.evidence_items.clear()
    for item in ctx.evidence:
        report.evidence_items.append(
            ResearchEvidence(
                source_type=item.source_type, article_id=item.article_id,
                cluster_id=item.cluster_id, card_id=item.card_id, event_id=item.event_id,
                title=item.title, url=item.url, published_at=item.published_at,
                retrieved_at=item.retrieved_at, claim=item.claim, confidence=item.confidence,
                metric_name=item.metric_name, metric_value=item.metric_value,
                metric_unit=item.metric_unit,
            )
        )
    ctx.s.flush()
    ctx.report_context = {
        "report_id": str(report.id), "report_type": report.report_type,
        "subject_name": report.subject_name, "ticker": report.ticker, "market": report.market,
        "user_notes": ctx.user_notes,
        "now_iso": ctx.now.isoformat(),
    }
    ctx.evidence_context = [
        {"id": str(item.id), "source_type": item.source_type, "title": item.title,
         "url": item.url, "claim": item.claim, "confidence": item.confidence}
        for item in report.evidence_items
    ]
    ctx.valid_evidence_ids = {item["id"] for item in ctx.evidence_context}


def agent_stage(ctx: PipelineContext) -> None:
    output_rows: dict[str, ResearchAgentOutput] = {}

    def runner(agent_key: str, upstream: dict[str, dict]) -> AgentExecutionResult:
        spec = AGENT_REGISTRY[agent_key]
        result = run_structured_agent(
            agent=spec, client=ctx.ai_client, report_context=ctx.report_context,
            evidence_context=ctx.evidence_context, upstream_outputs=upstream,
            valid_evidence_ids=ctx.valid_evidence_ids,
        )
        output_rows[agent_key] = ResearchAgentOutput(
            agent_key=agent_key, role=spec.role, source_project=spec.source_project,
            conclusion=result.conclusion, score=result.score, confidence=result.confidence,
            content_md=result.content_md, structured=result.structured,
        )
        if result.failed:
            raise RuntimeError(f"{agent_key} failed during structured AI generation.")
        return AgentExecutionResult(agent_key=agent_key, output=result.structured)

    ctx.upstream_outputs = run_agent_orchestration(
        ctx.s, ctx.report.id, agent_keys=list(ctx.workflow.agent_keys),
        runner=runner, synchronous=not ctx.concurrent, commit_each=ctx.commit_progress,
    )
    ctx.report.agent_outputs.clear()
    ctx.s.flush()
    ctx.report.agent_outputs.extend(
        output_rows[key] for key in ctx.workflow.agent_keys if key in output_rows
    )
    ctx.failed_agents = [
        key for key, run in runs_by_key(ctx.report).items() if run.status == "failed"
    ]


def sentiment_summary_to_dict(summary: SentimentSummary) -> dict:
    return {
        "sentiment_label": summary.sentiment_label, "score": summary.score,
        "drivers": summary.drivers, "contradictions": summary.contradictions,
        "window_start": summary.window_start.isoformat(),
        "window_end": summary.window_end.isoformat(),
        "expires_at": summary.expires_at.isoformat(),
    }


def sentiment_stage(ctx: PipelineContext) -> None:
    if "sentiment" not in ctx.workflow.provider_capabilities:
        return
    raw = ctx.upstream_outputs.get("market_sentiment", {})
    try:
        evidence = [
            SentimentEvidence(
                source_type=e["source_type"], title=e["title"], tone=e["tone"],
                score=float(e["score"]), observed_at=datetime.fromisoformat(e["observed_at"]),
                claim=e.get("claim", ""),
            )
            for e in raw.get("sentiment_evidence", [])
        ]
        if not evidence:
            ctx.warnings.append("缺少市场情绪证据")
            return
        summary = analyze_sentiment(evidence, now=ctx.now)
    except (KeyError, ValueError, TypeError) as exc:
        ctx.warnings.append(f"市场情绪证据解析失败: {exc}")
        return
    ctx.report.structured["sentiment"] = sentiment_summary_to_dict(summary)


def catalyst_stage(ctx: PipelineContext) -> None:
    if "catalyst_analyst" not in ctx.workflow.agent_keys:
        return
    raw = ctx.upstream_outputs.get("catalyst_analyst", {})
    catalysts = raw.get("catalysts", [])
    risk_matrix = raw.get("risk_matrix", [])
    if isinstance(catalysts, list):
        ctx.report.structured["catalysts"] = [
            item for item in catalysts if isinstance(item, dict)
        ]
    if isinstance(risk_matrix, list):
        ctx.report.structured["risk_matrix"] = [
            item for item in risk_matrix if isinstance(item, dict)
        ]


def macro_policy_stage(ctx: PipelineContext) -> None:
    if "macro_policy" not in ctx.workflow.agent_keys:
        return
    raw = ctx.upstream_outputs.get("macro_policy", {})
    macro_policy = raw.get("macro_policy")
    if isinstance(macro_policy, dict):
        ctx.report.structured["macro_policy"] = macro_policy


def technical_stage(ctx: PipelineContext) -> None:
    if "technical_analysis" not in ctx.workflow.agent_keys:
        return
    ohlcv = ctx.report.brief.get("ohlcv")
    if isinstance(ohlcv, list):
        ctx.report.structured["technical_analysis"] = analyze_technical_bars(ohlcv)
        return
    if ctx.technical_provider is not None:
        try:
            provider_bars = ctx.technical_provider.fetch_ohlcv(
                subject_name=ctx.report.subject_name,
                ticker=ctx.report.ticker,
                market=ctx.report.market,
                limit=120,
            )
        except Exception as exc:
            ctx.warnings.append(f"技术面行情数据获取失败: {exc}")
        else:
            if provider_bars:
                ctx.report.structured["technical_analysis"] = analyze_technical_bars(
                    provider_bars
                )
                return
    raw = ctx.upstream_outputs.get("technical_analysis", {})
    technical = raw.get("technical_analysis")
    if isinstance(technical, dict):
        ctx.report.structured["technical_analysis"] = technical


def crypto_stage(ctx: PipelineContext) -> None:
    crypto_keys = {
        "protocol": ("crypto_protocol", "crypto_protocol"),
        "tokenomics": ("tokenomics", "tokenomics"),
        "onchain": ("onchain_flow", "onchain_flow"),
    }
    if not any(agent_key in ctx.workflow.agent_keys for agent_key, _ in crypto_keys.values()):
        return
    crypto: dict[str, dict] = {}
    for section_key, (agent_key, payload_key) in crypto_keys.items():
        raw = ctx.upstream_outputs.get(agent_key, {})
        payload = raw.get(payload_key)
        if isinstance(payload, dict):
            crypto[section_key] = payload
    if crypto:
        ctx.report.structured["crypto"] = crypto


def _decimal_or_none(value) -> Decimal | None:
    if value is None:
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError):
        return None
    return result if result.is_finite() else None


def _strict_decimal(value) -> Decimal:
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError(f"non-finite decimal: {value!r}")
    return result


def _scenario_to_dict(scenario: ScenarioValuation) -> dict:
    return {"name": scenario.name, "target_eps": str(scenario.target_eps),
            "target_price": str(scenario.target_price)}


def _scenario_probability(raw: dict) -> Decimal | None:
    return _decimal_or_none(raw.get("probability"))


def _scenario_with_probability(
    scenario: ScenarioValuation, probabilities: list[Decimal], idx: int
) -> dict:
    row = _scenario_to_dict(scenario)
    if idx < len(probabilities):
        row["probability"] = str(probabilities[idx])
    return row


def valuation_stage(ctx: PipelineContext) -> None:
    if "financial_valuation" not in ctx.workflow.agent_keys:
        return
    raw = ctx.upstream_outputs.get("financial_valuation", {})
    eps = _decimal_or_none(raw.get("eps"))
    current_price = _decimal_or_none(raw.get("current_price"))
    try:
        raw_scenarios = raw.get("scenarios", [])
        assumptions = [
            ScenarioAssumption(
                name=a["name"], growth_rate=_strict_decimal(a["growth_rate"]),
                exit_pe=_strict_decimal(a["exit_pe"]), years=int(a["years"]),
            )
            for a in raw_scenarios
        ]
    except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
        ctx.warnings.append(f"估值情景解析失败: {exc}")
        return

    result = calculate_three_scenario_valuation(eps=eps, assumptions=assumptions)
    probabilities = [_scenario_probability(a) for a in raw_scenarios]
    weighted = calculate_weighted_target(
        current_price=current_price,
        scenarios=result.scenarios,
        probabilities=probabilities,
    )
    structured: dict = {
        "status": result.status, "warnings": list(result.warnings) + weighted.warnings,
        "three_scenario": [
            _scenario_with_probability(scenario, weighted.normalized_probabilities, idx)
            for idx, scenario in enumerate(result.scenarios)
        ],
    }
    if current_price is not None:
        structured["current_price"] = str(current_price)
    if weighted.weighted_target_price is not None:
        structured["weighted_target_price"] = str(weighted.weighted_target_price)
    if weighted.expected_upside_pct is not None:
        structured["expected_upside_pct"] = str(weighted.expected_upside_pct)

    dcf = raw.get("reverse_dcf")
    if isinstance(dcf, dict):
        try:
            structured["reverse_dcf"] = build_reverse_dcf(
                current_price=_strict_decimal(dcf["current_price"]),
                current_fcf_per_share=_strict_decimal(dcf["current_fcf_per_share"]),
                discount_rate=_strict_decimal(dcf["discount_rate"]),
                terminal_multiple=_strict_decimal(dcf["terminal_multiple"]),
                years=int(dcf["years"]),
            )
        except (KeyError, ValueError, InvalidOperation, TypeError, ZeroDivisionError) as exc:
            ctx.warnings.append(f"反向 DCF 解析失败: {exc}")

    comps_raw = raw.get("comps")
    if comps_raw:
        try:
            peers = [
                ComparablePeer(
                    name=c["name"], ticker=c.get("ticker", ""),
                    metric_name=c["metric_name"],
                    metric_value=_strict_decimal(c["metric_value"]),
                    source_url=c.get("source_url", ""),
                )
                for c in comps_raw
            ]
            structured["comps"] = [
                {"name": p.name, "ticker": p.ticker, "metric_name": p.metric_name,
                 "metric_value": str(p.metric_value), "source_url": p.source_url}
                for p in validate_comps(peers)
            ]
        except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
            ctx.warnings.append(f"comps 校验失败: {exc}")

    ctx.report.structured["valuation"] = structured


def handle_management(ctx: PipelineContext) -> None:
    evidence = [
        ManagementEvidence(id=str(item.id), source_type=item.source_type,
                           title=item.title, url=item.url or "")
        for item in ctx.report.evidence_items
    ]
    raw_claims = ctx.upstream_outputs.get("management_quality", {}).get("claims", [])
    claims = [
        ManagementClaim(claim_type=c.get("claim_type", ""), text=c.get("text", ""),
                        evidence_ids=list(c.get("evidence_ids", [])))
        for c in raw_claims if isinstance(c, dict)
    ]
    ctx.specialist_audits.extend(audit_management_claims(evidence=evidence, claims=claims))
    context = build_management_context(
        company_name=ctx.report.subject_name,
        manager_name=ctx.report.brief.get("manager_name"),
        evidence=evidence, claims=claims,
    )
    context["claims"] = [
        {"claim_type": c.claim_type, "text": c.text, "evidence_ids": c.evidence_ids}
        for c in claims
    ]
    ctx.report.structured["specialist"] = context


def handle_private_company(ctx: PipelineContext) -> None:
    raw = ctx.upstream_outputs.get("financial_valuation", {})
    claims = [
        PrivateCompanyClaim(claim_type=c.get("claim_type", ""), text=c.get("text", ""),
                            label=c.get("label", "fact"), source_url=c.get("source_url"))
        for c in raw.get("private_claims", []) if isinstance(c, dict)
    ]
    comparables = [
        ComparableCompanyEvidence(company_name=c.get("company_name", ""),
                                  ticker=c.get("ticker"), source_url=c.get("source_url", ""))
        for c in raw.get("comparables", []) if isinstance(c, dict)
    ]
    has_financials = bool(ctx.report.brief.get("has_financials"))
    context = build_private_company_context(
        company_name=ctx.report.subject_name, ticker=ctx.report.ticker,
        claims=claims, comparables=comparables, has_financials=has_financials,
    )
    context["claims"] = [
        {"claim_type": c.claim_type, "text": c.text, "label": c.label, "source_url": c.source_url}
        for c in claims
    ]
    context["comparables"] = [
        {"company_name": c.company_name, "ticker": c.ticker, "source_url": c.source_url}
        for c in comparables
    ]
    ctx.specialist_recommendation = (context["recommendation"], context["confidence"])
    ctx.report.structured["specialist"] = context


def _quality_inputs_from_brief(ctx: PipelineContext) -> list[CompanyQualityInput]:
    companies = ctx.report.brief.get("companies")
    if not companies:
        companies = [{"name": ctx.report.subject_name, "ticker": ctx.report.ticker}]
    return [
        CompanyQualityInput(
            name=c.get("name", ""), ticker=c.get("ticker"),
            metrics=c.get("metrics", {}), evidence_by_metric=c.get("evidence_by_metric", {}),
            governance_red_flags=list(c.get("governance_red_flags", [])),
        )
        for c in companies
    ]


def handle_quality_screen(ctx: PipelineContext) -> None:
    results = rank_quality_screen(_quality_inputs_from_brief(ctx))
    ctx.report.structured["specialist"] = {
        "screen": [
            {"name": r.name, "ticker": r.ticker, "status": r.status,
             "score": r.score, "reasons": r.reasons}
            for r in results
        ]
    }


def handle_portfolio_review(ctx: PipelineContext) -> None:
    holdings = [
        PortfolioHolding(
            ticker=h.get("ticker", ""), weight=float(h.get("weight", 0.0)),
            country=h.get("country", ""), sector=h.get("sector", ""),
            thesis_status=h.get("thesis_status"),
        )
        for h in ctx.report.brief.get("holdings", [])
    ]
    ctx.report.structured["specialist"] = build_portfolio_review(holdings)


def handle_thesis_tracker(ctx: PipelineContext) -> None:
    brief = ctx.report.brief
    record = ThesisRecord(
        subject_name=ctx.report.subject_name,
        original_thesis=brief.get("original_thesis", ""),
        key_assumptions=list(brief.get("key_assumptions", [])),
        kill_criteria=list(brief.get("kill_criteria", [])),
        status=brief.get("status", "intact"),
        evidence_updates=list(brief.get("evidence_updates", [])),
        recommendation=brief.get("recommendation"),
        explicit_override=bool(brief.get("explicit_override", False)),
    )
    ctx.report.structured["specialist"] = build_thesis_tracker(record)


SPECIALIST_HANDLERS: dict[str, Callable[[PipelineContext], None]] = {
    "management_deep_dive": handle_management,
    "private_company_research": handle_private_company,
    "quality_screen": handle_quality_screen,
    "portfolio_review": handle_portfolio_review,
}
SPECIALIST_HANDLERS["thesis_tracker"] = handle_thesis_tracker


def specialist_stage(ctx: PipelineContext) -> None:
    handler = SPECIALIST_HANDLERS.get(ctx.report.report_type)
    if handler is None:
        return
    try:
        handler(ctx)
    except ValueError as exc:
        ctx.specialist_audits.append(
            ResearchAudit(status="fail", checks={"specialist_validation_failed": True},
                          notes=str(exc))
        )


_VALID_RECS = {"buy", "watch", "avoid", "insufficient_data"}


def derive_base_recommendation(ctx: PipelineContext) -> tuple[str, str]:
    if not ctx.evidence:
        return "insufficient_data", "low"
    writer = ctx.upstream_outputs.get("report_writer", {})
    rec = writer.get("conclusion")
    conf = writer.get("confidence")
    if rec not in _VALID_RECS:
        # Aggregate specialist/persona conclusions: any "avoid" dominates; "buy" needs no avoid.
        conclusions = [
            out.get("conclusion") for out in ctx.upstream_outputs.values()
            if isinstance(out, dict)
        ]
        if "avoid" in conclusions:
            rec = "avoid"
        elif "buy" in conclusions:
            rec = "buy"
        else:
            rec = "watch"
    if conf not in {"low", "medium", "high"}:
        missing = sum(
            len(out["missing_data"]) for out in ctx.upstream_outputs.values()
            if isinstance(out, dict) and isinstance(out.get("missing_data"), list)
        )
        conf = "low" if missing >= 3 else "medium"
    return rec, conf


def recommendation_stage(ctx: PipelineContext) -> None:
    base_rec, base_conf = derive_base_recommendation(ctx)
    sentiment = ctx.report.structured.get("sentiment")
    if sentiment is not None:
        try:
            summary = SentimentSummary(
                sentiment_label=sentiment["sentiment_label"], score=sentiment["score"],
                drivers=sentiment["drivers"], contradictions=sentiment["contradictions"],
                window_start=datetime.fromisoformat(sentiment["window_start"]),
                window_end=datetime.fromisoformat(sentiment["window_end"]),
                expires_at=datetime.fromisoformat(sentiment["expires_at"]),
            )
            base_rec = apply_sentiment_to_recommendation(base_rec, summary)
        except (KeyError, ValueError, TypeError):
            pass
    if ctx.specialist_recommendation is not None:
        base_rec, base_conf = ctx.specialist_recommendation
    ctx.report.recommendation, ctx.report.confidence = base_rec, base_conf


def audit_stage(ctx: PipelineContext) -> None:
    report = ctx.report
    report.audits.clear()
    report.audits.append(
        ResearchAudit(
            status="warn" if report.recommendation == "insufficient_data" else "pass",
            checks={"has_evidence": bool(ctx.evidence), "has_agent_outputs": True,
                    "has_source_citations": bool(ctx.evidence)},
            notes="Baseline audit.",
        )
    )
    for agent_key in ctx.failed_agents:
        report.audits.append(
            ResearchAudit(status="warn", checks={"agent_failed": True, "agent_key": agent_key},
                          notes=f"{agent_key} failed during structured AI generation.")
        )
    for warning in ctx.warnings:
        report.audits.append(
            ResearchAudit(status="warn", checks={"pipeline_warning": True}, notes=warning)
        )
    # report.structured is already populated by earlier stages, so these checks fire for real.
    report.audits.extend(build_report_audits(report, now=ctx.now))
    report.audits.extend(ctx.specialist_audits)
    existing = {repr(sorted(a.checks.items())) for a in report.audits}
    for audit in run_workflow_audit_checks(report, ctx.workflow.audit_checks, now=ctx.now):
        if repr(sorted(audit.checks.items())) not in existing:
            report.audits.append(audit)


def render_stage(ctx: PipelineContext) -> None:
    report = ctx.report
    evidence_rows = "\n".join(
        f"| {idx + 1} | {item.title} | {item.claim} | {item.confidence} |"
        for idx, item in enumerate(ctx.evidence)
    ) or "| - | 暂无外部证据 | 需要补充财报、公告、数据源和行业资料 | low |"
    agent_rows = "\n".join(
        f"| {o.agent_key} | {o.source_project} | {o.conclusion or '-'} | {o.confidence} |"
        for o in report.agent_outputs
    )
    template_key = _template_key(ctx.workflow)
    template_context = {
        "title": report.title, "subject_name": report.subject_name, "ticker": report.ticker,
        "market": report.market, "recommendation": report.recommendation or "insufficient_data",
        "confidence": report.confidence or "low", "evidence_rows": evidence_rows,
        "agent_rows": agent_rows,
        "sentiment_section": render_sentiment_section(report.structured.get("sentiment")),
        "valuation_section": render_valuation_section(report.structured.get("valuation")),
        "catalyst_section": render_catalyst_section(report.structured.get("catalysts")),
        "risk_matrix_section": render_risk_matrix_section(report.structured.get("risk_matrix")),
        "macro_policy_section": render_macro_policy_section(
            report.structured.get("macro_policy")
        ),
        "technical_section": render_technical_section(
            report.structured.get("technical_analysis")
        ),
        "crypto_section": render_crypto_section(report.structured.get("crypto")),
        **render_specialist_context(
            report.report_type, report.structured.get("specialist"),
            subject_name=report.subject_name,
        ),
    }
    report.body_md = render_report_template(template_key, template_context)
    for warning in audit_required_sections(template_key, report.body_md):
        report.audits.append(
            ResearchAudit(status="warn", checks={"missing_required_section": True}, notes=warning)
        )


def run_pipeline(ctx: PipelineContext) -> None:
    ctx.report.structured = {}
    evidence_stage(ctx)
    agent_stage(ctx)
    sentiment_stage(ctx)
    catalyst_stage(ctx)
    macro_policy_stage(ctx)
    technical_stage(ctx)
    crypto_stage(ctx)
    valuation_stage(ctx)
    specialist_stage(ctx)
    recommendation_stage(ctx)
    ctx.report.structured = {
        **ctx.report.structured,
        "user_notes": ctx.user_notes,
        "evidence_count": len(ctx.evidence),
    }
    audit_stage(ctx)
    render_stage(ctx)

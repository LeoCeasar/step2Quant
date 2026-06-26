from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.models import ResearchReport
from step2quant.research.ai import FakeAIClient, ResearchAIClient, ResearchLLMClient
from step2quant.research.evidence import EvidenceProvider
from step2quant.research.pipeline import PipelineContext, run_pipeline
from step2quant.research.providers.financial_metrics import FinancialMetricsProvider
from step2quant.research.providers.fmp import FMPMetricClient
from step2quant.research.providers.local_articles import LocalArticlesEvidenceProvider
from step2quant.research.providers.tavily_search import TavilySearchClient
from step2quant.research.providers.web_search import WebSearchEvidenceProvider
from step2quant.research.repository import get_report
from step2quant.research.technical import TechnicalBarsProvider
from step2quant.research.workflows import get_workflow


def _default_providers(report: ResearchReport, session: Session) -> list[EvidenceProvider]:
    providers: list[EvidenceProvider] = [LocalArticlesEvidenceProvider(session=session)]
    settings = load_settings()
    tavily_key = getattr(settings, "tavily_api_key", "")
    if tavily_key:
        providers.append(
            WebSearchEvidenceProvider(client=TavilySearchClient(api_key=tavily_key))
        )
    fmp_key = getattr(settings, "fmp_api_key", "")
    if fmp_key and report.ticker:
        providers.append(
            FinancialMetricsProvider(client=FMPMetricClient(api_key=fmp_key))
        )
    return providers


def _default_ai_client() -> ResearchAIClient:
    ai = load_settings().ai
    if ai.enabled and ai.api_key and ai.model:
        return ResearchLLMClient(
            api_key=ai.api_key,
            model=ai.model,
            base_url=ai.base_url or "https://api.openai.com/v1",
            api_style=ai.api_style,
            timeout=ai.timeout,
        )
    return FakeAIClient()


def _default_technical_provider(report: ResearchReport) -> TechnicalBarsProvider | None:
    settings = load_settings()
    fmp_key = getattr(settings, "fmp_api_key", "")
    if fmp_key and report.ticker:
        return FMPMetricClient(api_key=fmp_key)
    return None


def generate_report(
    s: Session,
    report_id: UUID,
    *,
    user_notes: str | None = None,
    ai_client: ResearchAIClient | None = None,
    evidence_providers: list[EvidenceProvider] | None = None,
    technical_provider: TechnicalBarsProvider | None = None,
    now: datetime | None = None,
    concurrent: bool = False,
    commit_progress: bool = False,
) -> ResearchReport:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")

    report.status = "generating"
    report.error = None
    s.flush()

    ctx = PipelineContext(
        s=s,
        report=report,
        workflow=get_workflow(report.report_type),
        ai_client=ai_client or _default_ai_client(),
        providers=evidence_providers or _default_providers(report, s),
        technical_provider=technical_provider or _default_technical_provider(report),
        now=now or datetime.now(UTC),
        user_notes=user_notes,
        concurrent=concurrent,
        commit_progress=commit_progress,
    )
    run_pipeline(ctx)

    if report.status == "failed":
        failed = [run.agent_key for run in report.agent_runs if run.status == "failed"]
        report.error = report.error or f"required agents failed: {', '.join(failed)}"
    else:
        report.status = "ready"
    report.generated_at = ctx.now
    return report

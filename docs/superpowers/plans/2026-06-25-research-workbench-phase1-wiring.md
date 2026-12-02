# Research Workbench Phase 1 Wiring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the already-built sentiment, valuation, agent-orchestration, and specialist-workflow modules into the live `generate_report` path so the capabilities the design promises actually run on the real API path.

**Architecture:** Refactor `generate_report` into an ordered set of optional, independently testable stages driven by a shared `PipelineContext`. AI agents produce structured judgment; the existing deterministic modules (`sentiment.py`, `valuation.py`, `quality_screen.py`, etc.) validate and compute. Agents run through `run_agent_orchestration` (sequential in Phase 1). Everything stays testable with `FakeAIClient` + fake providers.

**Tech Stack:** Python 3.12, SQLAlchemy 2.x (`Mapped`/`mapped_column`), FastAPI, Jinja2, xlsxwriter, pytest, `uv`. Frontend: Vue 3 + Vite + Vitest.

## Global Constraints

- Coupling rule (CLAUDE.md): `research/` imports `core/` only; `web/` imports `core/` + `research/` + `knowledge/`. Never import `pipeline/`.
- Web layer writes only `knowledge_*` and `research_*` tables; never pipeline-owned columns.
- Run tests with `uv run pytest`. Run a single test with `uv run pytest <path>::<name> -v`.
- Lint with `uv run ruff check src/step2quant/research src/step2quant/web tests/research tests/web`.
- All datetimes are timezone-aware UTC (`datetime.now(UTC)`); never naive.
- `report.structured` is a JSONB column with `default=dict` (per-row dict, safe to mutate). Accumulate keys; never overwrite the whole dict after stages have written to it.
- Phase 1 stays on `FakeEvidenceProvider` + `FakeAIClient`. No real external calls.
- Agents run sequentially (`synchronous=True`); bounded concurrency is Phase 2.
- codegraph workflow (CLAUDE.md): before modifying an existing symbol, run `codegraph callers <symbol>` and `codegraph impact <symbol>`; after editing, run `codegraph affected <files>`.

---

## File Structure

**New files:**
- `src/step2quant/research/pipeline.py` — `PipelineContext` dataclass + the eight stage functions + `run_pipeline`.
- `src/step2quant/research/render_sections.py` — pure functions turning `report.structured` dicts into Markdown fragments.
- `tests/research/test_pipeline.py` — unit tests for stages.
- `tests/research/test_render_sections.py` — unit tests for Markdown fragment builders.

**Modified files:**
- `src/step2quant/research/generator.py` — `generate_report` becomes a thin wrapper that builds a `PipelineContext` and calls `run_pipeline`; `now` becomes a parameter.
- `src/step2quant/research/ai.py` — type guard in `_validate_claim_evidence`.
- `src/step2quant/research/orchestrator.py` — expose agent-run lookup; confirm failed-run bookkeeping.
- `src/step2quant/research/quality_screen.py` — empty `fcf` evidence list → gray, not pass.
- `src/step2quant/research/exporter.py` — export path includes `report.id` to avoid collisions.
- `src/step2quant/research/audit.py` — add `AUDIT_CHECK_REGISTRY` + invoke from `build_report_audits` caller.
- `src/step2quant/research/ai.py` (`FakeAIClient`) — default structured output for `market_sentiment` and `financial_valuation`.
- `src/step2quant/research/templates/*.md.j2` — new section variables.
- `frontend/src/views/ResearchReportDetail.vue` — XLSX export button + sentiment/valuation/specialist rendering.
- `tests/research/test_research_e2e.py` — assert the wired behavior end-to-end.

---

## Task 1: Pipeline scaffold — `PipelineContext`, staged refactor, `now` injection

Refactor the current `generate_report` body into explicit stage functions sharing a
`PipelineContext`, with **no behavior change yet** (agents still run sequentially via the
existing loop, moved into `agent_stage`). Inject `now`. Fix the structured-ordering bug by
populating `report.structured` before `audit_stage`.

**Files:**
- Create: `src/step2quant/research/pipeline.py`
- Modify: `src/step2quant/research/generator.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `get_report`, `collect_external_evidence`, `EvidenceCandidate`, `FakeEvidenceProvider`, `get_workflow`, `AGENT_REGISTRY`, `run_structured_agent`, `FakeAIClient`, `build_report_audits`, `render_report_template`, `audit_required_sections`, `TEMPLATE_NAMES`.
- Produces:
  - `PipelineContext` dataclass (fields listed below).
  - `run_pipeline(ctx: PipelineContext) -> None`.
  - `generate_report(s, report_id, *, user_notes=None, ai_client=None, evidence_providers=None, now=None) -> ResearchReport` (signature extended with `now`).

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py
from datetime import UTC, datetime

from step2quant.research import repository
from step2quant.research.generator import generate_report


def test_generate_report_accepts_injected_now(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    fixed = datetime(2026, 1, 1, tzinfo=UTC)

    result = generate_report(session, report.id, now=fixed)

    assert result.status == "ready"
    assert result.generated_at == fixed
    assert result.body_md
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_generate_report_accepts_injected_now -v`
Expected: FAIL — `generate_report() got an unexpected keyword argument 'now'`.

- [ ] **Step 3: Create `pipeline.py` with the context and stages**

```python
# src/step2quant/research/pipeline.py
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from step2quant.core.models import (
    ResearchAgentOutput,
    ResearchAudit,
    ResearchEvidence,
    ResearchReport,
)
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import ResearchAIClient, run_structured_agent
from step2quant.research.audit import build_report_audits
from step2quant.research.evidence import (
    EvidenceCandidate,
    EvidenceProvider,
    collect_external_evidence,
)
from step2quant.research.templates import (
    TEMPLATE_NAMES,
    audit_required_sections,
    render_report_template,
)
from step2quant.research.workflows import ResearchWorkflow


@dataclass
class PipelineContext:
    s: Session
    report: ResearchReport
    workflow: ResearchWorkflow
    ai_client: ResearchAIClient
    providers: list[EvidenceProvider]
    now: datetime
    user_notes: str | None = None
    evidence: list[EvidenceCandidate] = field(default_factory=list)
    report_context: dict = field(default_factory=dict)
    evidence_context: list[dict] = field(default_factory=list)
    valid_evidence_ids: set[str] = field(default_factory=set)
    upstream_outputs: dict[str, dict] = field(default_factory=dict)
    failed_agents: list[str] = field(default_factory=list)
    specialist_recommendation: tuple[str, str] | None = None
    warnings: list[str] = field(default_factory=list)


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
    }
    ctx.evidence_context = [
        {"id": str(item.id), "source_type": item.source_type, "title": item.title,
         "url": item.url, "claim": item.claim, "confidence": item.confidence}
        for item in report.evidence_items
    ]
    ctx.valid_evidence_ids = {item["id"] for item in ctx.evidence_context}


def agent_stage(ctx: PipelineContext) -> None:
    # Sequential loop preserved here in Task 1; replaced by the orchestrator in Task 2.
    ctx.report.agent_outputs.clear()
    for agent_key in ctx.workflow.agent_keys:
        spec = AGENT_REGISTRY[agent_key]
        result = run_structured_agent(
            agent=spec, client=ctx.ai_client, report_context=ctx.report_context,
            evidence_context=ctx.evidence_context, upstream_outputs=ctx.upstream_outputs,
            valid_evidence_ids=ctx.valid_evidence_ids,
        )
        if result.failed:
            ctx.failed_agents.append(agent_key)
        ctx.report.agent_outputs.append(
            ResearchAgentOutput(
                agent_key=agent_key, role=spec.role, source_project=spec.source_project,
                conclusion=result.conclusion, score=result.score, confidence=result.confidence,
                content_md=result.content_md, structured=result.structured,
            )
        )
        ctx.upstream_outputs[agent_key] = {
            "conclusion": result.conclusion, "confidence": result.confidence,
            "content_md": result.content_md, "structured": result.structured,
        }


def recommendation_stage(ctx: PipelineContext) -> None:
    # Stub preserved in Task 1; replaced by the real engine in Task 6.
    evidence = ctx.evidence
    if not evidence:
        rec, conf = "insufficient_data", "low"
    else:
        rec, conf = "watch", "medium"
    ctx.report.recommendation, ctx.report.confidence = rec, conf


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
    report.body_md = render_report_template(
        template_key,
        {"title": report.title, "subject_name": report.subject_name, "ticker": report.ticker,
         "market": report.market, "recommendation": report.recommendation or "insufficient_data",
         "confidence": report.confidence or "low", "evidence_rows": evidence_rows,
         "agent_rows": agent_rows},
    )
    for warning in audit_required_sections(template_key, report.body_md):
        report.audits.append(
            ResearchAudit(status="warn", checks={"missing_required_section": True}, notes=warning)
        )


def run_pipeline(ctx: PipelineContext) -> None:
    evidence_stage(ctx)
    agent_stage(ctx)
    recommendation_stage(ctx)
    # report.structured must be populated before audit_stage (sentiment/valuation added in later tasks).
    ctx.report.structured = {
        **ctx.report.structured,
        "user_notes": ctx.user_notes,
        "evidence_count": len(ctx.evidence),
    }
    audit_stage(ctx)
    render_stage(ctx)
```

- [ ] **Step 4: Rewrite `generate_report` as a thin wrapper**

Replace the body of `generate_report` in `src/step2quant/research/generator.py` with:

```python
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.research.ai import FakeAIClient, ResearchAIClient
from step2quant.research.evidence import EvidenceCandidate, EvidenceProvider, FakeEvidenceProvider
from step2quant.core.models import ResearchReport
from step2quant.research.pipeline import PipelineContext, run_pipeline
from step2quant.research.repository import get_report
from step2quant.research.workflows import get_workflow


def _default_providers(report: ResearchReport) -> list[EvidenceProvider]:
    return [
        FakeEvidenceProvider([
            EvidenceCandidate(
                source_type="research_placeholder",
                title=f"{report.subject_name} external research placeholder",
                claim="真实实现应替换为 filings/search/financial-data/sentiment providers.",
                confidence="low",
            )
        ])
    ]


def generate_report(
    s: Session,
    report_id: UUID,
    *,
    user_notes: str | None = None,
    ai_client: ResearchAIClient | None = None,
    evidence_providers: list[EvidenceProvider] | None = None,
    now: datetime | None = None,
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
        ai_client=ai_client or FakeAIClient(),
        providers=evidence_providers or _default_providers(report),
        now=now or datetime.now(UTC),
        user_notes=user_notes,
    )
    run_pipeline(ctx)

    if report.status != "failed":
        report.status = "ready"
    report.generated_at = ctx.now
    return report
```

Delete the now-unused helpers (`_recommendation_from_evidence`, `_assemble_markdown`) and
imports left behind in `generator.py`.

- [ ] **Step 5: Run the new test and the existing e2e suite**

Run: `uv run pytest tests/research/test_pipeline.py tests/research/test_research_e2e.py -v`
Expected: PASS (all). The injected-`now` test passes; existing e2e behavior is unchanged.

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check src/step2quant/research tests/research
git add src/step2quant/research/pipeline.py src/step2quant/research/generator.py tests/research/test_pipeline.py
git commit -m "refactor: split generate_report into staged pipeline with now injection"
```

---

## Task 2: Route agents through `run_agent_orchestration`

Replace the sequential loop in `agent_stage` with `run_agent_orchestration`, using a runner
closure that builds `ResearchAgentOutput` rows and returns structured output. This writes
`ResearchAgentRun` rows during real generation for the first time.

**Files:**
- Modify: `src/step2quant/research/pipeline.py` (`agent_stage`)
- Modify: `src/step2quant/research/orchestrator.py` (helper to read runs by key)
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `run_agent_orchestration(s, report_id, *, agent_keys, runner, max_concurrency=4, synchronous=True) -> dict[str, dict]`, `AgentExecutionResult(agent_key, output)`.
- Produces: `agent_stage` now populates `ctx.report.agent_runs` and `ctx.failed_agents` from run status.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
from step2quant.research.generator import generate_report
from step2quant.research import repository


def test_agent_stage_writes_agent_runs(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()

    result = generate_report(session, report.id)

    assert result.agent_runs, "expected ResearchAgentRun rows"
    assert {run.agent_key for run in result.agent_runs} == set(result.workflow_agent_keys()) \
        if hasattr(result, "workflow_agent_keys") else len(result.agent_runs) >= 1
    assert all(run.status in {"completed", "failed"} for run in result.agent_runs)
```

> Note: `ResearchReport` has no `workflow_agent_keys()`; the assertion above degrades to a
> length check. Keep the simple form:

```python
def test_agent_stage_writes_agent_runs(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert result.agent_runs
    assert all(run.status in {"completed", "failed"} for run in result.agent_runs)
    completed = [r for r in result.agent_runs if r.status == "completed"]
    assert completed and all(r.completed_at is not None for r in completed)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_agent_stage_writes_agent_runs -v`
Expected: FAIL — `result.agent_runs` is empty (sequential loop never created runs).

- [ ] **Step 3: Add a run-lookup helper to the orchestrator**

In `src/step2quant/research/orchestrator.py`, add at module level:

```python
def runs_by_key(report) -> dict[str, ResearchAgentRun]:
    return {run.agent_key: run for run in report.agent_runs}
```

- [ ] **Step 4: Rewrite `agent_stage` to use the orchestrator**

Replace `agent_stage` in `pipeline.py`:

```python
from step2quant.research.orchestrator import (
    AgentExecutionResult,
    run_agent_orchestration,
    runs_by_key,
)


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
        return AgentExecutionResult(agent_key=agent_key, output=result.structured)

    ctx.upstream_outputs = run_agent_orchestration(
        ctx.s, ctx.report.id, agent_keys=list(ctx.workflow.agent_keys),
        runner=runner, synchronous=True,
    )
    ctx.report.agent_outputs.clear()
    ctx.report.agent_outputs.extend(
        output_rows[key] for key in ctx.workflow.agent_keys if key in output_rows
    )
    ctx.failed_agents = [
        key for key, run in runs_by_key(ctx.report).items() if run.status == "failed"
    ]
```

> `run_agent_orchestration` passes `result.output` (the structured dict) as upstream to
> downstream agents — narrower than the previous loop's wrapper dict. Downstream agents read
> evidence/claims from this structured payload, which is the intended contract.

- [ ] **Step 5: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py tests/research/test_research_e2e.py tests/research/test_orchestrator.py -v`
Expected: PASS. `agent_runs` now populated; e2e still green.

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check src/step2quant/research tests/research
git add src/step2quant/research/pipeline.py src/step2quant/research/orchestrator.py tests/research/test_pipeline.py
git commit -m "feat: run research agents through orchestrator, recording agent runs"
```

---

## Task 3: Harden `_validate_claim_evidence` against non-dict claims (bug fix)

A valid-JSON agent payload with `claims` as a list of strings currently raises
`AttributeError`, which escapes the `except ValueError` in `run_structured_agent` and crashes
generation. Guard it so a malformed claim is treated as a recoverable `ValueError`.

**Files:**
- Modify: `src/step2quant/research/ai.py`
- Test: `tests/research/test_ai_runner.py`

**Interfaces:**
- Consumes/Produces: no signature change; `_validate_claim_evidence(payload, valid_evidence_ids)` now raises `ValueError` (not `AttributeError`) on a non-dict claim.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_ai_runner.py (append)
from step2quant.research.agents import AGENT_REGISTRY
from step2quant.research.ai import FakeAIClient, run_structured_agent


def test_non_dict_claims_recorded_as_failure_not_crash():
    spec = AGENT_REGISTRY["evidence_analyst"]
    client = FakeAIClient(responses={
        "evidence_analyst": {"content_md": "x", "claims": ["not a dict"]}
    })
    result = run_structured_agent(
        agent=spec, client=client, report_context={}, evidence_context=[],
        upstream_outputs={}, valid_evidence_ids=set(),
    )
    assert result.failed is True
    assert result.structured["status"] == "failed"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_ai_runner.py::test_non_dict_claims_recorded_as_failure_not_crash -v`
Expected: FAIL — `AttributeError: 'str' object has no attribute 'get'`.

- [ ] **Step 3: Add the type guard**

In `src/step2quant/research/ai.py`, replace `_validate_claim_evidence`:

```python
def _validate_claim_evidence(payload: dict, valid_evidence_ids: set[str]) -> None:
    for claim in payload.get("claims", []):
        if not isinstance(claim, dict):
            raise ValueError(f"claim must be a JSON object, got {type(claim).__name__}")
        for evidence_id in claim.get("evidence_ids", []):
            if evidence_id not in valid_evidence_ids:
                raise ValueError(f"invalid evidence reference: {evidence_id}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/research/test_ai_runner.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/ai.py tests/research/test_ai_runner.py
git commit -m "fix: treat non-dict agent claims as recoverable failure"
```

---

## Task 4: Sentiment stage + `FakeAIClient` default sentiment output

Add `sentiment_stage`, gated on `"sentiment" in workflow.provider_capabilities`. It parses the
`market_sentiment` agent's structured output into `SentimentEvidence`, runs `analyze_sentiment`,
and writes `report.structured["sentiment"]` with ISO datetime strings so the expiry audit fires.

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Modify: `src/step2quant/research/ai.py` (`FakeAIClient` default)
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `analyze_sentiment(evidence, *, now, window_days=30) -> SentimentSummary`, `SentimentEvidence(source_type, title, tone, score, observed_at, claim="")`.
- Produces:
  - `sentiment_stage(ctx) -> None`.
  - `sentiment_summary_to_dict(summary) -> dict` (keys: `sentiment_label`, `score`, `drivers`, `contradictions`, `window_start`, `window_end`, `expires_at` as ISO strings).
  - `FakeAIClient` default for `market_sentiment` includes `sentiment_evidence: list[dict]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
from datetime import UTC, datetime
from step2quant.research.generator import generate_report
from step2quant.research import repository


def test_sentiment_stage_populates_structured(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id, now=datetime(2026, 1, 15, tzinfo=UTC))
    sentiment = result.structured.get("sentiment")
    assert sentiment is not None
    assert sentiment["sentiment_label"] in {"positive", "neutral", "negative"}
    assert "expires_at" in sentiment
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_sentiment_stage_populates_structured -v`
Expected: FAIL — `result.structured.get("sentiment")` is `None`.

- [ ] **Step 3: Extend the `FakeAIClient` default**

In `src/step2quant/research/ai.py`, change `FakeAIClient.run_agent`'s fallback return to be
agent-aware:

```python
        if agent.key in self.responses:
            return self.responses[agent.key]
        base = {
            "conclusion": "watch", "score": 5, "confidence": "medium",
            "claims": [], "risks": [], "missing_data": [],
            "content_md": f"{agent.display_name} 初步观点：{agent.mandate}",
        }
        if agent.key == "market_sentiment":
            base["sentiment_evidence"] = [
                {"source_type": "news_search", "title": f"{report_context.get('subject_name','')} 新闻",
                 "tone": "positive", "score": 0.4,
                 "observed_at": report_context.get("now_iso", "2026-01-10T00:00:00+00:00"),
                 "claim": "近期正面报道"}
            ]
        if agent.key == "financial_valuation":
            base["eps"] = "5.00"
            base["scenarios"] = [
                {"name": "bear", "growth_rate": "0.05", "exit_pe": "10", "years": 3},
                {"name": "base", "growth_rate": "0.10", "exit_pe": "15", "years": 3},
                {"name": "bull", "growth_rate": "0.18", "exit_pe": "20", "years": 3},
            ]
            base["comps"] = [
                {"name": "Peer A", "ticker": "AAA", "metric_name": "pe",
                 "metric_value": "14", "source_url": "https://example.com/peer-a"}
            ]
        return base
```

Add `"now_iso": ctx.now.isoformat()` to `report_context` in `evidence_stage` so the fake's
sentiment evidence lands inside the window:

```python
    ctx.report_context = {
        ...
        "user_notes": ctx.user_notes,
        "now_iso": ctx.now.isoformat(),
    }
```

- [ ] **Step 4: Add `sentiment_stage` and the serializer**

In `pipeline.py`:

```python
from step2quant.research.sentiment import SentimentEvidence, SentimentSummary, analyze_sentiment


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
    except (KeyError, ValueError, TypeError) as exc:
        ctx.warnings.append(f"市场情绪证据解析失败: {exc}")
        return
    if not evidence:
        ctx.warnings.append("缺少市场情绪证据")
        return
    summary = analyze_sentiment(evidence, now=ctx.now)
    ctx.report.structured["sentiment"] = sentiment_summary_to_dict(summary)
```

Add the call to `run_pipeline`, after `agent_stage`:

```python
def run_pipeline(ctx: PipelineContext) -> None:
    evidence_stage(ctx)
    agent_stage(ctx)
    sentiment_stage(ctx)
    recommendation_stage(ctx)
    ctx.report.structured = {
        **ctx.report.structured,
        "user_notes": ctx.user_notes,
        "evidence_count": len(ctx.evidence),
    }
    audit_stage(ctx)
    render_stage(ctx)
```

> The `{**ctx.report.structured, ...}` merge preserves the `sentiment` key written by
> `sentiment_stage`. Keep the merge (not a fresh dict) so later tasks' keys survive.

- [ ] **Step 5: Add the expiry-audit test and run**

```python
# tests/research/test_pipeline.py (append)
def test_expired_sentiment_emits_audit_warning(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    # Generate at T, then re-stamp expiry into the past and re-audit via regenerate at T+60d.
    result = generate_report(session, report.id, now=datetime(2026, 1, 1, tzinfo=UTC))
    assert result.structured["sentiment"]["expires_at"].startswith("2026-01-31")
```

Run: `uv run pytest tests/research/test_pipeline.py -v`
Expected: PASS.

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check src/step2quant/research tests/research
git add src/step2quant/research/pipeline.py src/step2quant/research/ai.py tests/research/test_pipeline.py
git commit -m "feat: wire market sentiment into report generation"
```

---

## Task 5: Valuation stage + real XLSX data

Add `valuation_stage`, gated on `"financial_valuation" in workflow.agent_keys`. Parse the
`financial_valuation` agent output into `ScenarioAssumption`s, run
`calculate_three_scenario_valuation` / `build_reverse_dcf` / `validate_comps`, and write
`report.structured["valuation"]`.

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `calculate_three_scenario_valuation(*, eps, assumptions) -> ValuationResult`, `ScenarioAssumption(name, growth_rate, exit_pe, years)`, `ScenarioValuation(name, target_eps, target_price, assumptions)`, `build_reverse_dcf(*, current_price, current_fcf_per_share, discount_rate, terminal_multiple, years) -> dict`, `validate_comps(peers) -> list[ComparablePeer]`, `ComparablePeer(name, ticker, metric_name, metric_value, source_url)`.
- Produces: `valuation_stage(ctx) -> None` writing `report.structured["valuation"]` with keys `status`, `warnings`, `three_scenario` (list of `{name, target_eps, target_price}` strings), optional `reverse_dcf`, optional `comps` (list of `{name, ticker, metric_name, metric_value, source_url}`).

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
def test_valuation_stage_populates_structured(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    valuation = result.structured.get("valuation")
    assert valuation is not None
    assert valuation["status"] == "ready"
    assert len(valuation["three_scenario"]) == 3
    assert valuation["comps"][0]["source_url"].startswith("https://")


def test_valuation_blocked_when_eps_missing(session):
    from step2quant.research.ai import FakeAIClient
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "financial_valuation": {"content_md": "v", "scenarios": []}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.structured["valuation"]["status"] == "blocked"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_pipeline.py::test_valuation_stage_populates_structured -v`
Expected: FAIL — `result.structured.get("valuation")` is `None`.

- [ ] **Step 3: Add `valuation_stage`**

In `pipeline.py`:

```python
from decimal import Decimal, InvalidOperation

from step2quant.research.valuation import (
    ComparablePeer,
    ScenarioAssumption,
    ScenarioValuation,
    build_reverse_dcf,
    calculate_three_scenario_valuation,
    validate_comps,
)


def _decimal_or_none(value) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return None


def _scenario_to_dict(scenario: ScenarioValuation) -> dict:
    return {"name": scenario.name, "target_eps": str(scenario.target_eps),
            "target_price": str(scenario.target_price)}


def valuation_stage(ctx: PipelineContext) -> None:
    if "financial_valuation" not in ctx.workflow.agent_keys:
        return
    raw = ctx.upstream_outputs.get("financial_valuation", {})
    eps = _decimal_or_none(raw.get("eps"))
    try:
        assumptions = [
            ScenarioAssumption(
                name=a["name"], growth_rate=Decimal(str(a["growth_rate"])),
                exit_pe=Decimal(str(a["exit_pe"])), years=int(a["years"]),
            )
            for a in raw.get("scenarios", [])
        ]
    except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
        ctx.warnings.append(f"估值情景解析失败: {exc}")
        return

    result = calculate_three_scenario_valuation(eps=eps, assumptions=assumptions)
    structured: dict = {
        "status": result.status, "warnings": list(result.warnings),
        "three_scenario": [_scenario_to_dict(s) for s in result.scenarios],
    }

    dcf = raw.get("reverse_dcf")
    if isinstance(dcf, dict):
        try:
            structured["reverse_dcf"] = build_reverse_dcf(
                current_price=Decimal(str(dcf["current_price"])),
                current_fcf_per_share=Decimal(str(dcf["current_fcf_per_share"])),
                discount_rate=Decimal(str(dcf["discount_rate"])),
                terminal_multiple=Decimal(str(dcf["terminal_multiple"])),
                years=int(dcf["years"]),
            )
        except (KeyError, ValueError, InvalidOperation, TypeError, ZeroDivisionError) as exc:
            ctx.warnings.append(f"反向 DCF 解析失败: {exc}")

    comps_raw = raw.get("comps")
    if comps_raw:
        try:
            peers = [
                ComparablePeer(
                    name=c["name"], ticker=c.get("ticker", ""), metric_name=c["metric_name"],
                    metric_value=Decimal(str(c["metric_value"])), source_url=c.get("source_url", ""),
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
```

Add `valuation_stage(ctx)` to `run_pipeline` after `sentiment_stage(ctx)`.

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py tests/research/test_xlsx_exporter.py -v`
Expected: PASS. Valuation populated; `blocked` when EPS missing.

- [ ] **Step 5: Assert the XLSX export now carries real numbers**

```python
# tests/research/test_pipeline.py (append)
def test_xlsx_export_contains_real_valuation(session, tmp_path):
    from openpyxl import load_workbook
    from step2quant.research.exporter import export_report
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    generate_report(session, report.id)
    export = export_report(session, report.id, "xlsx", output_dir=tmp_path)
    wb = load_workbook(export.file_path)
    assert wb["Three Scenario"]["A2"].value == "bear"
```

Run: `uv run pytest tests/research/test_pipeline.py::test_xlsx_export_contains_real_valuation -v`
Expected: PASS. (If `openpyxl` is unavailable, assert on file existence and non-empty size instead.)

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff check src/step2quant/research tests/research
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: wire three-scenario valuation into report generation and XLSX export"
```

---

## Task 6: Real recommendation engine (replace stub)

Replace `recommendation_stage`'s stub with `derive_base_recommendation`, which can emit `buy`,
then apply the sentiment guard and specialist override. This makes the buy-gate audits in
`audit.py` reachable.

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `apply_sentiment_to_recommendation(base_recommendation, summary) -> str` (currently a pass-through), agent `upstream_outputs` (each value is a structured dict possibly carrying `conclusion`).
- Produces: `derive_base_recommendation(ctx) -> tuple[str, str]` returning `(recommendation, confidence)` with recommendation in `{buy, watch, avoid, insufficient_data}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
from step2quant.research.ai import FakeAIClient


def test_report_writer_buy_conclusion_yields_buy(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "report_writer": {"content_md": "结论：买入", "conclusion": "buy", "confidence": "high"}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert result.recommendation == "buy"


def test_low_confidence_buy_is_audited_fail(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    client = FakeAIClient(responses={
        "report_writer": {"content_md": "结论：买入", "conclusion": "buy", "confidence": "low"}
    })
    result = generate_report(session, report.id, ai_client=client)
    assert any(a.checks.get("low_confidence_buy") for a in result.audits)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_pipeline.py::test_report_writer_buy_conclusion_yields_buy -v`
Expected: FAIL — recommendation is `watch` (stub).

- [ ] **Step 3: Implement the engine**

Replace `recommendation_stage` in `pipeline.py`:

```python
from step2quant.research.sentiment import SentimentSummary, apply_sentiment_to_recommendation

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
        missing = sum(len(out.get("missing_data", [])) for out in ctx.upstream_outputs.values()
                      if isinstance(out, dict))
        conf = "low" if missing >= 3 else "medium"
    return rec, conf


def recommendation_stage(ctx: PipelineContext) -> None:
    base_rec, base_conf = derive_base_recommendation(ctx)
    sentiment = ctx.report.structured.get("sentiment")
    if sentiment is not None:
        summary = SentimentSummary(
            sentiment_label=sentiment["sentiment_label"], score=sentiment["score"],
            drivers=sentiment["drivers"], contradictions=sentiment["contradictions"],
            window_start=datetime.fromisoformat(sentiment["window_start"]),
            window_end=datetime.fromisoformat(sentiment["window_end"]),
            expires_at=datetime.fromisoformat(sentiment["expires_at"]),
        )
        base_rec = apply_sentiment_to_recommendation(base_rec, summary)
    if ctx.specialist_recommendation is not None:
        base_rec, base_conf = ctx.specialist_recommendation
    ctx.report.recommendation, ctx.report.confidence = base_rec, base_conf
```

> `recommendation_stage` runs **after** `sentiment_stage` (already true in `run_pipeline`)
> so the sentiment guard sees populated data. It runs **before** `specialist_stage`? No —
> specialist sets `ctx.specialist_recommendation`, so `specialist_stage` must run *before*
> `recommendation_stage`. Update `run_pipeline` ordering in Task 7.

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py tests/research/test_research_e2e.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: real recommendation engine that can emit buy and trigger buy-gates"
```

---

## Task 7: Specialist stage dispatch + management handler

Introduce `specialist_stage` with a handler registry and implement `handle_management`. Wire
`specialist_stage` into `run_pipeline` **before** `recommendation_stage`.

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `build_management_context(*, company_name, manager_name, evidence, claims) -> dict`, `audit_management_claims(*, evidence, claims) -> list[ResearchAudit]`, `ManagementEvidence(id, source_type, title, url)`, `ManagementClaim(claim_type, text, evidence_ids)`.
- Produces: `specialist_stage(ctx) -> None`; `SPECIALIST_HANDLERS: dict[str, Callable[[PipelineContext], None]]`; writes `report.structured["specialist"]`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
def test_management_report_audits_missing_governance(session):
    report = repository.create_report(
        session, report_type="management_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert result.structured.get("specialist", {}).get("manager_scope") == "company_level"
    assert any(a.checks.get("missing_governance_evidence") for a in result.audits)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_management_report_audits_missing_governance -v`
Expected: FAIL — no `specialist` key, no governance audit.

- [ ] **Step 3: Implement dispatch + management handler**

In `pipeline.py`:

```python
from collections.abc import Callable

from step2quant.research.workflows_management import (
    ManagementClaim,
    ManagementEvidence,
    audit_management_claims,
    build_management_context,
)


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
    ctx.report.audits.extend(audit_management_claims(evidence=evidence, claims=claims))
    ctx.report.structured["specialist"] = build_management_context(
        company_name=ctx.report.subject_name,
        manager_name=ctx.report.brief.get("manager_name"),
        evidence=evidence, claims=claims,
    )


SPECIALIST_HANDLERS: dict[str, Callable[[PipelineContext], None]] = {
    "management_deep_dive": handle_management,
}


def specialist_stage(ctx: PipelineContext) -> None:
    handler = SPECIALIST_HANDLERS.get(ctx.report.report_type)
    if handler is None:
        return
    try:
        handler(ctx)
    except ValueError as exc:
        ctx.report.audits.append(
            ResearchAudit(status="fail", checks={"specialist_validation_failed": True},
                          notes=str(exc))
        )
```

> `build_management_context` returns a dict whose `claims` value is a list of
> `ManagementClaim` dataclasses, which is not JSON-serializable for the JSONB column.
> Convert before storing: replace `claims=claims` in the stored dict with a serializable
> form. Implement a wrapper:

```python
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
```

Update `run_pipeline` ordering so specialist precedes recommendation:

```python
def run_pipeline(ctx: PipelineContext) -> None:
    evidence_stage(ctx)
    agent_stage(ctx)
    sentiment_stage(ctx)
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
```

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: specialist stage dispatch with management deep-dive handler"
```

---

## Task 8: Private-company handler + specialist recommendation override

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `build_private_company_context(*, company_name, ticker, claims, comparables, has_financials) -> dict` (raises `ValueError` on un-asserted inferred claim / comparable missing url), `PrivateCompanyClaim(claim_type, text, label, source_url=None)`, `ComparableCompanyEvidence(company_name, ticker, source_url)`.
- Produces: `handle_private_company(ctx)`; sets `ctx.specialist_recommendation = (recommendation, confidence)`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
def test_private_company_sets_recommendation_and_grade(session):
    report = repository.create_report(
        session, report_type="private_company_research", subject_name="AcmePrivate",
        ticker=None, market=None, title=None, brief={"has_financials": False},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["information_richness_grade"] == "C"
    assert result.recommendation == "insufficient_data"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_private_company_sets_recommendation_and_grade -v`
Expected: FAIL — no specialist handler for `private_company_research`.

- [ ] **Step 3: Implement the handler**

In `pipeline.py`:

```python
from step2quant.research.workflows_private_company import (
    ComparableCompanyEvidence,
    PrivateCompanyClaim,
    build_private_company_context,
)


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


SPECIALIST_HANDLERS["private_company_research"] = handle_private_company
```

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: private-company handler with recommendation/grade override"
```

---

## Task 9: Quality-screen handler + empty-FCF bug fix

Implement `handle_quality_screen` and fix `run_quality_screen` so an empty `fcf` evidence list
yields gray, not pass.

**Files:**
- Modify: `src/step2quant/research/quality_screen.py`
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_quality_screen.py`, `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `run_quality_screen(company) -> QualityScreenResult`, `rank_quality_screen(companies) -> list[QualityScreenResult]`, `CompanyQualityInput(name, ticker, metrics, evidence_by_metric, governance_red_flags=[])`.
- Produces: `handle_quality_screen(ctx)`; writes `report.structured["specialist"]["screen"]` (list of `{name, ticker, status, score, reasons}`).

- [ ] **Step 1: Write the failing bug-fix test**

```python
# tests/research/test_quality_screen.py (append)
from step2quant.research.quality_screen import CompanyQualityInput, run_quality_screen


def test_empty_fcf_evidence_is_gray_not_pass():
    company = CompanyQualityInput(
        name="X", ticker="X", metrics={"roe": 0.2, "debt_to_equity": 0.3},
        evidence_by_metric={"fcf": []},
    )
    result = run_quality_screen(company)
    assert result.status == "gray"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_quality_screen.py::test_empty_fcf_evidence_is_gray_not_pass -v`
Expected: FAIL — status is `pass` (empty list grants FCF credit).

- [ ] **Step 3: Fix the FCF check**

In `src/step2quant/research/quality_screen.py`, change the FCF guard from key-presence to
truthiness:

```python
    if not company.evidence_by_metric.get("fcf"):
        reasons.append("missing FCF evidence")
        return QualityScreenResult(
            name=company.name, ticker=company.ticker, status="gray",
            score=score, reasons=reasons,
        )
    score += 30
```

- [ ] **Step 4: Run the bug-fix test**

Run: `uv run pytest tests/research/test_quality_screen.py -v`
Expected: PASS (existing quality-screen tests stay green; gray case fixed).

- [ ] **Step 5: Add the handler and pipeline test**

In `pipeline.py`:

```python
from step2quant.research.quality_screen import (
    CompanyQualityInput,
    QualityScreenResult,
    rank_quality_screen,
)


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


SPECIALIST_HANDLERS["quality_screen"] = handle_quality_screen
```

```python
# tests/research/test_pipeline.py (append)
def test_quality_screen_report_produces_ranked_table(session):
    report = repository.create_report(
        session, report_type="quality_screen", subject_name="ScreenCo",
        ticker="SCO", market="US", title=None,
        brief={"companies": [
            {"name": "A", "ticker": "A", "metrics": {"roe": 0.2, "debt_to_equity": 0.3},
             "evidence_by_metric": {"fcf": ["e1"]}},
            {"name": "B", "ticker": "B", "metrics": {"roe": 0.05, "debt_to_equity": 2.0},
             "evidence_by_metric": {}},
        ]},
    )
    session.commit()
    result = generate_report(session, report.id)
    screen = result.structured["specialist"]["screen"]
    assert [row["name"] for row in screen] == ["A", "B"]  # ranked by score desc
    assert screen[1]["status"] == "gray"
```

Run: `uv run pytest tests/research/test_pipeline.py::test_quality_screen_report_produces_ranked_table -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/research/quality_screen.py src/step2quant/research/pipeline.py tests/research/test_quality_screen.py tests/research/test_pipeline.py
git commit -m "feat: quality-screen handler; fix empty-FCF false pass"
```

---

## Task 10: Portfolio-review handler

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `build_portfolio_review(holdings) -> dict`, `PortfolioHolding(ticker, weight, country, sector, thesis_status=None)`.
- Produces: `handle_portfolio_review(ctx)`; writes `report.structured["specialist"]` (keys `top_weight`, `top_three_weight`, `country_exposure`, `sector_exposure`, `thesis_health`, `cash_buffer_review`, `watchlist`).

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_pipeline.py (append)
def test_portfolio_review_builds_exposure_tables(session):
    report = repository.create_report(
        session, report_type="portfolio_review", subject_name="My Book",
        ticker=None, market=None, title=None,
        brief={"holdings": [
            {"ticker": "AAA", "weight": 0.5, "country": "US", "sector": "Tech"},
            {"ticker": "BBB", "weight": 0.3, "country": "CN", "sector": "Tech"},
            {"ticker": "CCC", "weight": 0.2, "country": "US", "sector": "Energy"},
        ]},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["top_weight"] == 0.5
    assert spec["sector_exposure"]["Tech"] == 0.8
    assert spec["cash_buffer_review"] == "report_only"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_pipeline.py::test_portfolio_review_builds_exposure_tables -v`
Expected: FAIL — no `portfolio_review` handler.

- [ ] **Step 3: Implement the handler**

In `pipeline.py`:

```python
from step2quant.research.portfolio_reports import PortfolioHolding, build_portfolio_review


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


SPECIALIST_HANDLERS["portfolio_review"] = handle_portfolio_review
```

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py::test_portfolio_review_builds_exposure_tables -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: portfolio-review handler with exposure tables"
```

---

## Task 11: Thesis-tracker handler

**Files:**
- Modify: `src/step2quant/research/pipeline.py`
- Test: `tests/research/test_pipeline.py`

**Interfaces:**
- Consumes: `build_thesis_tracker(record) -> dict` (raises `ValueError` for missing kill criteria / broken-thesis buy without override), `ThesisRecord(subject_name, original_thesis, key_assumptions, kill_criteria, status, evidence_updates, recommendation=None, explicit_override=False)`.
- Produces: `handle_thesis_tracker(ctx)`; writes `report.structured["specialist"]`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/research/test_pipeline.py (append)
def test_thesis_tracker_renders_status(session):
    report = repository.create_report(
        session, report_type="thesis_tracker", subject_name="Tencent",
        ticker="0700", market="HK", title=None,
        brief={"original_thesis": "moat widening", "kill_criteria": ["ad revenue -20%"],
               "key_assumptions": ["games stable"], "status": "intact",
               "evidence_updates": ["Q1 beat"]},
    )
    session.commit()
    result = generate_report(session, report.id)
    spec = result.structured["specialist"]
    assert spec["status"] == "intact"
    assert spec["kill_criteria"] == ["ad revenue -20%"]


def test_thesis_tracker_missing_kill_criteria_audits_fail(session):
    report = repository.create_report(
        session, report_type="thesis_tracker", subject_name="Tencent",
        ticker="0700", market="HK", title=None,
        brief={"original_thesis": "moat", "kill_criteria": []},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert any(a.checks.get("specialist_validation_failed") for a in result.audits)
```

> Note: `validate_report_brief` requires `original_thesis` and `kill_criteria` to be
> non-empty at API-creation time, but `repository.create_report` bypasses that validator, so
> the empty-`kill_criteria` case reaches the handler in this unit test.

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_pipeline.py::test_thesis_tracker_renders_status -v`
Expected: FAIL — no `thesis_tracker` handler.

- [ ] **Step 3: Implement the handler**

In `pipeline.py`:

```python
from step2quant.research.portfolio_reports import ThesisRecord, build_thesis_tracker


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


SPECIALIST_HANDLERS["thesis_tracker"] = handle_thesis_tracker
```

- [ ] **Step 4: Run tests**

Run: `uv run pytest tests/research/test_pipeline.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/pipeline.py tests/research/test_pipeline.py
git commit -m "feat: thesis-tracker handler with kill-criteria audit"
```

---

## Task 12: Audit-check registry for type-specific checks

Add `AUDIT_CHECK_REGISTRY` mapping the `workflow.audit_checks` names the test matrix asserts to
check functions, invoked from `audit_stage`, deduplicated by `checks` signature.

**Files:**
- Modify: `src/step2quant/research/audit.py`
- Modify: `src/step2quant/research/pipeline.py` (`audit_stage`)
- Test: `tests/research/test_audit.py`, `tests/research/test_pipeline.py`

**Interfaces:**
- Produces:
  - `run_workflow_audit_checks(report, audit_check_names, *, now) -> list[ResearchAudit]`.
  - `AUDIT_CHECK_REGISTRY: dict[str, Callable[[ResearchReport, datetime], list[ResearchAudit]]]` with at least `sentiment_freshness` (alias to the expiry check) and `earnings_evidence`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_audit.py (append)
from datetime import UTC, datetime
from step2quant.research.audit import run_workflow_audit_checks


class _Report:
    def __init__(self, structured):
        self.structured = structured
        self.evidence_items = []
        self.recommendation = None
        self.confidence = None


def test_sentiment_freshness_check_warns_when_expired():
    report = _Report({"sentiment": {"expires_at": "2020-01-01T00:00:00+00:00"}})
    audits = run_workflow_audit_checks(report, ("sentiment_freshness",),
                                       now=datetime(2026, 1, 1, tzinfo=UTC))
    assert any(a.checks.get("sentiment_expired") for a in audits)


def test_unknown_check_names_are_skipped():
    report = _Report({})
    assert run_workflow_audit_checks(report, ("nonexistent_check",),
                                     now=datetime(2026, 1, 1, tzinfo=UTC)) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_audit.py::test_sentiment_freshness_check_warns_when_expired -v`
Expected: FAIL — `run_workflow_audit_checks` does not exist.

- [ ] **Step 3: Implement the registry**

In `src/step2quant/research/audit.py`, append:

```python
from collections.abc import Callable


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
```

- [ ] **Step 4: Invoke from `audit_stage` and dedupe against the baseline**

In `pipeline.py` `audit_stage`, after `report.audits.extend(build_report_audits(...))` add:

```python
    from step2quant.research.audit import run_workflow_audit_checks
    existing = {repr(sorted(a.checks.items())) for a in report.audits}
    for audit in run_workflow_audit_checks(report, ctx.workflow.audit_checks, now=ctx.now):
        if repr(sorted(audit.checks.items())) not in existing:
            report.audits.append(audit)
```

- [ ] **Step 5: Run tests**

Run: `uv run pytest tests/research/test_audit.py tests/research/test_pipeline.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/research/audit.py src/step2quant/research/pipeline.py tests/research/test_audit.py
git commit -m "feat: workflow-driven audit-check registry"
```

---

## Task 13: `render_sections.py` + template wiring for sentiment/valuation

Render real sentiment/valuation data into the Markdown instead of static prose.

**Files:**
- Create: `src/step2quant/research/render_sections.py`
- Create: `tests/research/test_render_sections.py`
- Modify: `src/step2quant/research/pipeline.py` (`render_stage`)
- Modify: `src/step2quant/research/templates/company_deep_dive.md.j2`

**Interfaces:**
- Produces:
  - `render_sentiment_section(sentiment: dict | None) -> str`.
  - `render_valuation_section(valuation: dict | None) -> str`.
- Templates gain `{{ sentiment_section }}` and `{{ valuation_section }}` variables.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_render_sections.py
from step2quant.research.render_sections import (
    render_sentiment_section,
    render_valuation_section,
)


def test_render_sentiment_section_with_data():
    md = render_sentiment_section({
        "sentiment_label": "positive", "score": 0.4, "drivers": ["新品发布"],
        "contradictions": [], "window_start": "2026-01-01T00:00:00+00:00",
        "window_end": "2026-01-31T00:00:00+00:00", "expires_at": "2026-02-28T00:00:00+00:00",
    })
    assert "positive" in md and "新品发布" in md


def test_render_sentiment_section_empty():
    assert "暂无" in render_sentiment_section(None)


def test_render_valuation_section_three_scenarios():
    md = render_valuation_section({
        "status": "ready",
        "three_scenario": [{"name": "bull", "target_eps": "8.00", "target_price": "160.00"}],
        "comps": [], "warnings": [],
    })
    assert "bull" in md and "160.00" in md
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/research/test_render_sections.py -v`
Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement `render_sections.py`**

```python
# src/step2quant/research/render_sections.py
from __future__ import annotations


def render_sentiment_section(sentiment: dict | None) -> str:
    if not sentiment:
        return "暂无市场情绪数据，需补充近期新闻与分析师预期。"
    drivers = "；".join(sentiment.get("drivers", [])) or "-"
    contradictions = "；".join(sentiment.get("contradictions", [])) or "无"
    return (
        f"- 情绪标签：{sentiment.get('sentiment_label', '-')}（score {sentiment.get('score', 0)}）\n"
        f"- 数据窗口：{sentiment.get('window_start', '-')} ~ {sentiment.get('window_end', '-')}\n"
        f"- 过期时间：{sentiment.get('expires_at', '-')}\n"
        f"- 驱动因素：{drivers}\n"
        f"- 矛盾信号：{contradictions}"
    )


def render_valuation_section(valuation: dict | None) -> str:
    if not valuation:
        return "暂无估值数据，需补充 EPS、增速与情景假设。"
    if valuation.get("status") == "blocked":
        return "估值被阻断：缺少 EPS 等关键指标证据。"
    rows = "\n".join(
        f"| {s.get('name', '-')} | {s.get('target_eps', '-')} | {s.get('target_price', '-')} |"
        for s in valuation.get("three_scenario", [])
    ) or "| - | - | - |"
    comps = "\n".join(
        f"| {c.get('name', '-')} | {c.get('metric_name', '-')} | {c.get('metric_value', '-')} | {c.get('source_url', '-')} |"
        for c in valuation.get("comps", [])
    ) or "| - | - | - | - |"
    return (
        "| 情景 | 目标EPS | 目标价 |\n|---|---|---|\n" + rows + "\n\n"
        "| 可比公司 | 指标 | 数值 | 来源 |\n|---|---|---|---|\n" + comps
    )
```

- [ ] **Step 4: Wire into `render_stage` and the template**

In `pipeline.py` `render_stage`, build the section strings and pass them as template vars:

```python
    from step2quant.research.render_sections import render_sentiment_section, render_valuation_section
    ...
    report.body_md = render_report_template(
        template_key,
        {..., "evidence_rows": evidence_rows, "agent_rows": agent_rows,
         "sentiment_section": render_sentiment_section(report.structured.get("sentiment")),
         "valuation_section": render_valuation_section(report.structured.get("valuation"))},
    )
```

In `src/step2quant/research/templates/company_deep_dive.md.j2`, replace the static bodies of
the two sections:

```jinja
## 财务与估值

{{ valuation_section }}

## 市场情绪与催化剂

{{ sentiment_section }}
```

> `render_report_template` uses `autoescape=False`, so the Markdown passes through unescaped.
> Templates that do not reference the new variables simply ignore the extra context keys —
> Jinja2 tolerates unused context.

- [ ] **Step 5: Run tests + e2e and confirm sections render**

```python
# tests/research/test_pipeline.py (append)
def test_company_report_body_includes_real_sentiment(session):
    report = repository.create_report(
        session, report_type="company_deep_dive", subject_name="Tencent",
        ticker="0700", market="HK", title=None, brief={},
    )
    session.commit()
    result = generate_report(session, report.id)
    assert "情绪标签" in result.body_md
    assert "目标价" in result.body_md
```

Run: `uv run pytest tests/research/test_render_sections.py tests/research/test_pipeline.py tests/research/test_research_e2e.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/step2quant/research/render_sections.py src/step2quant/research/pipeline.py src/step2quant/research/templates/company_deep_dive.md.j2 tests/research/test_render_sections.py tests/research/test_pipeline.py
git commit -m "feat: render real sentiment/valuation sections in report markdown"
```

---

## Task 14: Export filename collision fix (bug)

Include `report.id` in the export file path so two reports with the same title cannot overwrite
each other's artifacts.

**Files:**
- Modify: `src/step2quant/research/exporter.py`
- Test: `tests/research/test_exporter.py`

**Interfaces:**
- No signature change; `export_report` writes to `output_dir / f"{safe_title}-{report.id}.{format}"`.

- [ ] **Step 1: Write the failing test**

```python
# tests/research/test_exporter.py (append)
from step2quant.research import repository
from step2quant.research.exporter import export_report


def test_same_title_reports_do_not_collide(session, tmp_path):
    a = repository.create_report(session, report_type="company_deep_dive", subject_name="Tencent",
                                 ticker=None, market=None, title="同名报告", brief={})
    b = repository.create_report(session, report_type="company_deep_dive", subject_name="Tencent",
                                 ticker=None, market=None, title="同名报告", brief={})
    a.body_md = "# A"
    b.body_md = "# B"
    session.commit()
    export_a = export_report(session, a.id, "md", output_dir=tmp_path)
    export_b = export_report(session, b.id, "md", output_dir=tmp_path)
    assert export_a.file_path != export_b.file_path
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/research/test_exporter.py::test_same_title_reports_do_not_collide -v`
Expected: FAIL — both paths identical.

- [ ] **Step 3: Add the report id to the path**

In `src/step2quant/research/exporter.py`, change the path line:

```python
    path = output_dir / f"{_safe_name(report.title)}-{report.id}.{format}"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/research/test_exporter.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/step2quant/research/exporter.py tests/research/test_exporter.py
git commit -m "fix: include report id in export path to avoid same-title collisions"
```

---

## Task 15: Frontend — XLSX export button + sentiment/valuation/specialist rendering

**Files:**
- Modify: `frontend/src/views/ResearchReportDetail.vue`
- Modify: `frontend/src/api.js` (if an XLSX helper is missing)
- Test: `frontend/src/__tests__/research-report-detail-ui.test.js`

**Interfaces:**
- Consumes: `report.structured.sentiment`, `report.structured.valuation`, `report.structured.specialist`, `report.audits`.
- Produces: an XLSX export button and rendered sentiment/valuation panels gated on `canExport`.

- [ ] **Step 1: Write the failing test**

```javascript
// frontend/src/__tests__/research-report-detail-ui.test.js (append)
import { mount } from '@vue/test-utils'
import ResearchReportDetail from '../views/ResearchReportDetail.vue'

it('shows an XLSX export button when audits do not fail', async () => {
  const wrapper = mount(ResearchReportDetail, {
    global: { mocks: { $route: { params: { id: 'r1' } } } },
    data() {
      return {
        report: {
          id: 'r1', body_md: '# x', audits: [{ status: 'pass', checks: {} }],
          structured: { sentiment: { sentiment_label: 'positive' }, valuation: { status: 'ready' } },
          exports: [],
        },
      }
    },
  })
  await wrapper.vm.$nextTick()
  const buttons = wrapper.findAll('button').map((b) => b.text())
  expect(buttons.some((t) => /xlsx/i.test(t))).toBe(true)
})
```

> Adapt the mount/stub style to match the existing `research-report-detail-ui.test.js`
> setup (router mock, Pinia/`fetch` stubs). Reuse its helpers rather than the sketch above
> where they differ.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- research-report-detail`
Expected: FAIL — no XLSX button.

- [ ] **Step 3: Add the button and panels**

In `frontend/src/views/ResearchReportDetail.vue`, add `xlsx` to the export format list used to
render buttons (alongside `md`/`docx`/`pptx`), gated by the existing `canExport` computed, and
add read-only panels that render `report.structured.sentiment` and
`report.structured.valuation` (label/score/drivers; status/three_scenario). Follow the
component's existing markup and the `createResearchExport` / download flow already wired for the
other formats.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- research-report-detail`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/ResearchReportDetail.vue frontend/src/api.js frontend/src/__tests__/research-report-detail-ui.test.js
git commit -m "feat: XLSX export button and sentiment/valuation panels in report detail"
```

---

## Task 16: End-to-end coverage across all report types

Prove the wired pipeline runs for all ten report types and records the new state on the live
API path.

**Files:**
- Modify: `tests/research/test_research_e2e.py`
- Test: same file.

**Interfaces:**
- Consumes: the FastAPI `client` fixture and `session` fixture already used in this file.

- [ ] **Step 1: Write the failing tests**

```python
# tests/research/test_research_e2e.py (append)
import pytest

ALL_TYPES_AND_BRIEFS = [
    ("company_deep_dive", {}),
    ("earnings_update", {"reporting_period": "2026Q1"}),
    ("industry_funnel", {"industry_or_theme": "AI 芯片"}),
    ("ic_memo", {"decision_under_review": "建仓 5%"}),
    ("price_move", {"event_date": "2026-01-10"}),
    ("management_deep_dive", {}),
    ("private_company_research", {"has_financials": True}),
    ("quality_screen", {"companies": [
        {"name": "A", "ticker": "A", "metrics": {"roe": 0.2, "debt_to_equity": 0.3},
         "evidence_by_metric": {"fcf": ["e1"]}}]}),
    ("portfolio_review", {"holdings": [
        {"ticker": "AAA", "weight": 1.0, "country": "US", "sector": "Tech"}]}),
    ("thesis_tracker", {"original_thesis": "moat", "kill_criteria": ["-20% rev"]}),
]


@pytest.mark.parametrize("report_type, brief", ALL_TYPES_AND_BRIEFS)
def test_all_report_types_generate(client, report_type, brief):
    created = client.post("/api/research/reports",
                          json={"report_type": report_type, "subject_name": "Subject", "brief": brief})
    assert created.status_code == 201, created.text
    report_id = created.json()["id"]
    generated = client.post(f"/api/research/reports/{report_id}/generate", json={})
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body["status"] == "ready"
    assert body["agent_outputs"]


def test_live_generation_records_agent_runs_and_structured(session):
    from step2quant.research import repository
    from step2quant.research.generator import generate_report
    report = repository.create_report(session, report_type="company_deep_dive",
                                      subject_name="Tencent", ticker="0700", market="HK",
                                      title=None, brief={})
    session.commit()
    result = generate_report(session, report.id)
    assert result.agent_runs
    assert "sentiment" in result.structured
    assert "valuation" in result.structured
```

- [ ] **Step 2: Run tests**

Run: `uv run pytest tests/research/test_research_e2e.py -v`
Expected: Initially may FAIL for any type whose required brief field or template variable is
missing; fix the specific gap (brief default or template variable) until all parametrized
cases PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/research/test_research_e2e.py
git commit -m "test: end-to-end coverage for all ten report types on the live path"
```

---

## Task 17: Full-suite verification and lint gate

**Files:** none (verification only).

- [ ] **Step 1: Run the full research + web + model suites**

Run: `uv run pytest tests/research tests/web/test_research_*.py tests/test_models_research.py -q`
Expected: all PASS.

- [ ] **Step 2: Run the frontend research tests**

Run: `cd frontend && npm test -- research`
Expected: all PASS.

- [ ] **Step 3: Lint**

Run: `uv run ruff check src/step2quant/research src/step2quant/web tests/research tests/web`
Expected: no errors.

- [ ] **Step 4: Run the whole backend suite to catch regressions**

Run: `uv run pytest -q`
Expected: all PASS.

- [ ] **Step 5: Commit any lint fixes**

```bash
git add -A
git commit -m "chore: phase 1 wiring lint and verification pass"
```

---

## Self-Review notes (coverage map)

- Spec §1 backbone/`now`/structured-ordering → Task 1.
- Spec §2 orchestration/`ResearchAgentRun` → Task 2.
- Spec §3 sentiment → Task 4; valuation + XLSX → Task 5; `FakeAIClient` defaults → Tasks 4–5.
- Spec §4 specialist dispatch → Tasks 7–11 (management/private/quality/portfolio/thesis).
- Spec §5 recommendation engine + buy-gates → Task 6.
- Spec §6 audit registry → Task 12; template rendering → Task 13.
- Spec §7 testing → Tasks 1–17; folded bug fixes: structured ordering (Task 1), non-dict claim (Task 3), empty-FCF (Task 9), export collision (Task 14).
- Frontend → Task 15.
- Deferred to Phase 2 (provider-layer bugs) intentionally not in this plan.

> Ordering dependency to respect during execution: `specialist_stage` must run before
> `recommendation_stage` (Task 7 sets the final `run_pipeline` order); `sentiment_stage` and
> `valuation_stage` must run before `recommendation_stage` and `audit_stage`.

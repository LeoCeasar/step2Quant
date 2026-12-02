# Research Workbench Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a research workbench to `step2Quant` that combines `ai-berkshire`'s Chinese value-investing report framework, `ai-hedge-fund`'s multi-investor persona analysis, and `financial-services`' institutional report discipline to generate auditable investment research reports.

**Architecture:** Build this as a new `research` domain inside `step2Quant`, not as a fork or direct import of the three external repos. The first version stores report briefs, agent outputs, external evidence, audits, final Markdown reports, and export artifacts in Postgres. Evidence collection must be external-research-first: official filings, investor relations materials, financial data pages/APIs, web/news search, and market sentiment sources are primary; existing `step2Quant` articles/signals/knowledge cards are optional context, not authoritative report evidence.

**Tech Stack:** Python 3.12+, SQLAlchemy 2, Alembic/Postgres JSONB, FastAPI, Pydantic, Click CLI, pytest, httpx, BeautifulSoup/lxml where needed, Vue 3 + Vite + Vitest, Markdown rendering via existing `frontend/src/markdown.js`, DOCX export via `python-docx`, PPT export via `python-pptx`.

**Test Plan:** See `docs/plans/2026-06-25-research-workbench-test-plan.md` for functional boundaries, non-goals, test levels, and the full test case matrix.

---

## Product Brainstorm

### Product Positioning

The new feature should be a Chinese investment research platform inside the current `step2Quant` console. It should not trade, place orders, or run backtests. Its job is to run fresh outside research, collect cited evidence, add market sentiment, and turn the result into a publishable Markdown report with DOCX/PPT export options.

### What To Integrate From Each Project

| Source | Product Role | Keep | Do Not Bring Into MVP |
|---|---|---|---|
| `ai-berkshire` | Report framework and investment discipline | 四大师框架, clear recommendation, price bands, risk checklist, data verification, report audit | Full Claude Code team tooling, every existing skill, personal track-record framing |
| `ai-hedge-fund` | Viewpoint diversity | Buffett, Munger, Graham, Lynch, Burry, Damodaran style persona outputs with signal/confidence/reasoning | Trading order generation, portfolio sizing, short/cover actions, backtester |
| `financial-services` | Institutional production standard | initiation/update report formats, evidence citation discipline, model/audit stage gates, DOCX/PPT artifact discipline | Full Excel model builder, paid data-provider MCP dependency as a hard requirement |

### MVP Report Types

| Type | Route Label | First Version Scope |
|---|---|---|
| Single-company deep dive | 公司深度报告 | Core MVP. One company/ticker, external evidence, market sentiment, multi-agent sections, final Markdown, DOCX/PPT export. |
| Earnings update | 财报点评 | Stub in templates, implement after deep dive. |
| Industry funnel | 行业漏斗 | Stub in templates, implement after evidence retrieval is stable. |
| Portfolio review | 组合审视 | Later; out of MVP because the user explicitly excludes backtesting and wants report generation first. |

### Target User Flow

1. User opens `投研工作台`.
2. User clicks `新建报告`.
3. User selects report type, company name, ticker, market, time horizon, and optional notes.
4. Backend creates a `ResearchReport` in `draft` status.
5. User clicks `生成报告`.
6. Backend collects evidence from external sources first:
   - official filings and annual/interim reports
   - investor relations pages, earnings releases, presentations, call transcripts
   - public financial data sources used by the three reference projects
   - web/news search for current developments
   - market sentiment sources such as recent news tone, analyst headlines, social/search trend proxies where available
   - optional local context from `articles`, `article_analyses`, `news_clusters`, `market_events`, and `knowledge_cards`
7. Backend runs a structured multi-agent pipeline:
   - data/evidence analyst
   - business analyst
   - financial/valuation analyst
   - industry/risk analyst
   - market sentiment analyst
   - investor persona panel
   - synthesis writer
   - audit agent
8. UI shows final Markdown report, agent outputs, evidence ledger, sentiment summary, and export buttons for DOCX/PPT.

### Core Product Rules

- Every generated report has a clear conclusion: `买入`, `观察`, `回避`, or `资料不足`.
- Every agent output must be structured; no free-floating prose as the only artifact.
- Final report must separate `facts`, `inferences`, and `assumptions`.
- Evidence must cite title/document name, URL, published/filing date, source type, and retrieval timestamp.
- Missing data is acceptable and must be visible. The system must not fake financial numbers.
- MVP output is Markdown first. DOCX/PPT export buttons are part of the report detail experience; Excel modeling remains a later phase.
- The platform integrates concepts and templates from the three projects, not direct copied runtime dependencies.

### Evidence Strategy

Local `step2Quant` articles, signal clusters, and knowledge cards are useful for context, but they are not sufficient as report evidence. The research workbench needs a separate evidence layer inspired by the three financial projects:

| Evidence Class | Source Pattern | Why It Matters | MVP Handling |
|---|---|---|---|
| Official filings | SEC/EDGAR, HKEX, exchange filings, company annual/interim reports | Highest authority for financial data and risk factors | Manual URL/search adapter plus structured evidence rows |
| Investor relations | Earnings releases, presentations, transcripts | Timely business and management commentary | Web search adapter with cited URLs |
| Financial data pages/APIs | Financial datasets, StockAnalysis/Macrotrends-like pages, public quote/metric endpoints | Cross-check revenue, profit, shares, market cap, valuation multiples | Store metric name/value/unit/source/date |
| News and web search | Current news, regulatory updates, industry changes | Fresh developments and catalyst context | Query by company/ticker/year and store claims with links |
| Market sentiment | News tone, analyst headline direction, social/search trend proxies, short interest/options if available | Separates fundamentals from current market mood | Independent sentiment agent and sentiment evidence rows |
| Local step2Quant context | Existing articles, signal clusters, knowledge cards, market events | Personal research memory and previously collected material | Optional context, clearly labeled as local context |

### Market Sentiment Layer

Market sentiment should be included, but it must not dominate the fundamental recommendation. Treat it as a separate lens with explicit scope:

| Sentiment Signal | Interpretation | Report Use |
|---|---|---|
| Recent news tone | Positive/negative catalyst drift | `市场情绪与催化剂` section |
| Analyst headline/revision direction | Sell-side expectation shift | Estimate-risk context, not proof of value |
| Price/volume momentum snapshot | Market positioning and attention | Timing/context, not backtest |
| Social/search trend proxy | Retail attention or controversy | Warning flag for crowded narratives |
| Short interest/options proxy when available | Bearish pressure or event-risk pricing | Risk appendix |

The sentiment agent outputs `sentiment_label`, `score`, `drivers`, `contradictions`, and `expiration`: sentiment decays quickly, so the final report must display the data window and retrieval date.

---

## Data Model

### New Tables

| Table | Purpose |
|---|---|
| `research_reports` | One report request and final generated report. |
| `research_agent_outputs` | Structured output from each specialist/persona/synthesis/audit agent. |
| `research_evidence` | Evidence ledger attached to a report. Stores external URLs/metrics/sentiment items and can optionally point to local articles/clusters/cards/events. |
| `research_audits` | Report-level quality checks and pass/fail warnings. |
| `research_exports` | Generated Markdown/DOCX/PPT artifacts with file path, format, and creation timestamp. |

### Status Values

Use plain strings for now:

- report status: `draft`, `generating`, `ready`, `failed`
- recommendation: `buy`, `watch`, `avoid`, `insufficient_data`
- audit status: `pass`, `warn`, `fail`
- export format: `md`, `docx`, `pptx`

---

## Implementation Tasks

### Task 1: Add Research Models And Migration

**Files:**
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/011_research_workbench.py`
- Test: `tests/test_models_research.py`

**Step 1: Write the failing model test**

Create `tests/test_models_research.py`:

```python
from datetime import UTC, datetime

from step2quant.core.models import (
    ResearchAgentOutput,
    ResearchAudit,
    ResearchEvidence,
    ResearchExport,
    ResearchReport,
)


def test_research_report_relationships(session):
    report = ResearchReport(
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title="Tencent 投资研究报告",
        status="draft",
        brief={"horizon": "3-5y"},
    )
    session.add(report)
    session.flush()

    evidence = ResearchEvidence(
        report_id=report.id,
        source_type="external_url",
        title="Tencent annual results",
        url="https://example.com/tencent",
        published_at=datetime(2026, 3, 20, tzinfo=UTC),
        claim="2025 revenue grew double digit",
        confidence="medium",
    )
    output = ResearchAgentOutput(
        report_id=report.id,
        agent_key="buffett_persona",
        role="investor_persona",
        source_project="ai-hedge-fund",
        conclusion="watch",
        score=4,
        confidence="medium",
        content_md="好公司，但需要安全边际。",
        structured={"bull": ["cash flow"], "bear": ["regulation"]},
    )
    audit = ResearchAudit(
        report_id=report.id,
        status="warn",
        checks={"missing_financials": True},
        notes="关键财务数据不足。",
    )
    export = ResearchExport(
        report_id=report.id,
        format="md",
        file_path="tmp/research/tencent.md",
    )
    session.add_all([evidence, output, audit, export])
    session.commit()

    loaded = session.get(ResearchReport, report.id)
    assert loaded is not None
    assert loaded.agent_outputs[0].agent_key == "buffett_persona"
    assert loaded.evidence_items[0].title == "Tencent annual results"
    assert loaded.audits[0].status == "warn"
    assert loaded.exports[0].format == "md"
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/pytest tests/test_models_research.py -q
```

Expected: FAIL because `ResearchReport`, `ResearchAgentOutput`, `ResearchEvidence`, `ResearchAudit`, and `ResearchExport` do not exist.

**Step 3: Add SQLAlchemy models**

Add to `src/step2quant/core/models.py` after `Report` or before `Article`:

```python
class ResearchReport(Base):
    __tablename__ = "research_reports"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(256), nullable=False)
    ticker: Mapped[str | None] = mapped_column(String(32), nullable=True)
    market: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    recommendation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    brief: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    structured: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    body_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    agent_outputs = orm_relationship(
        "ResearchAgentOutput", cascade="all, delete-orphan", back_populates="report"
    )
    evidence_items = orm_relationship(
        "ResearchEvidence", cascade="all, delete-orphan", back_populates="report"
    )
    audits = orm_relationship("ResearchAudit", cascade="all, delete-orphan", back_populates="report")
    exports = orm_relationship("ResearchExport", cascade="all, delete-orphan", back_populates="report")


class ResearchAgentOutput(Base):
    __tablename__ = "research_agent_outputs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_reports.id"), nullable=False
    )
    agent_key: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)
    source_project: Mapped[str] = mapped_column(String(64), nullable=False)
    conclusion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    structured: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    report = orm_relationship("ResearchReport", back_populates="agent_outputs")

    __table_args__ = (
        UniqueConstraint("report_id", "agent_key", name="uq_research_agent_report_key"),
        Index("ix_research_agent_outputs_report_id", "report_id"),
    )


class ResearchEvidence(Base):
    __tablename__ = "research_evidence"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_reports.id"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    article_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("articles.id"), nullable=True
    )
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("news_clusters.id"), nullable=True
    )
    card_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_cards.id"), nullable=True
    )
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("market_events.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    metric_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metric_value: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metric_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    report = orm_relationship("ResearchReport", back_populates="evidence_items")
    article = orm_relationship("Article", foreign_keys=[article_id])

    __table_args__ = (Index("ix_research_evidence_report_id", "report_id"),)


class ResearchAudit(Base):
    __tablename__ = "research_audits"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_reports.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    checks: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    report = orm_relationship("ResearchReport", back_populates="audits")

    __table_args__ = (Index("ix_research_audits_report_id", "report_id"),)


class ResearchExport(Base):
    __tablename__ = "research_exports"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_reports.id"), nullable=False
    )
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    report = orm_relationship("ResearchReport", back_populates="exports")

    __table_args__ = (
        UniqueConstraint("report_id", "format", name="uq_research_export_report_format"),
        Index("ix_research_exports_report_id", "report_id"),
    )
```

**Step 4: Add migration**

Create `migrations/versions/011_research_workbench.py` with:

- `research_reports`
- `research_agent_outputs`
- `research_evidence`
- `research_audits`
- `research_exports`
- indexes listed in the models
- downgrade drops tables in reverse order

Use the same Alembic style as existing migration files.

**Step 5: Run test to verify it passes**

Run:

```bash
.venv/bin/pytest tests/test_models_research.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/core/models.py migrations/versions/011_research_workbench.py tests/test_models_research.py
git commit -m "feat(research): add research workbench models"
```

---

### Task 2: Add Research DTOs

**Files:**
- Modify: `src/step2quant/web/schemas.py`
- Test: `tests/web/test_research_schemas.py`

**Step 1: Write failing schema tests**

Create `tests/web/test_research_schemas.py`:

```python
from step2quant.web.schemas import ResearchReportCreate, ResearchReportDetail


def test_research_report_create_defaults_to_company_deep_dive():
    payload = ResearchReportCreate(subject_name="Tencent")

    assert payload.report_type == "company_deep_dive"
    assert payload.title is None
    assert payload.brief == {}


def test_research_report_detail_has_nested_artifacts():
    fields = ResearchReportDetail.model_fields

    assert "agent_outputs" in fields
    assert "evidence_items" in fields
    assert "audits" in fields
    assert "exports" in fields
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/web/test_research_schemas.py -q
```

Expected: FAIL because DTOs do not exist.

**Step 3: Add DTOs**

Append to `src/step2quant/web/schemas.py`:

```python
class ResearchReportCreate(BaseModel):
    report_type: str = Field(default="company_deep_dive", max_length=64)
    subject_name: str = Field(min_length=1, max_length=256)
    ticker: str | None = Field(default=None, max_length=32)
    market: str | None = Field(default=None, max_length=32)
    title: str | None = None
    brief: dict = Field(default_factory=dict)


class ResearchReportGenerate(BaseModel):
    selected_article_ids: list[UUID] = Field(default_factory=list)
    selected_cluster_ids: list[UUID] = Field(default_factory=list)
    selected_card_ids: list[UUID] = Field(default_factory=list)
    selected_event_ids: list[UUID] = Field(default_factory=list)
    user_notes: str | None = None


class ResearchAgentOutputOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    agent_key: str
    role: str
    source_project: str
    conclusion: str | None
    score: int | None
    confidence: str
    content_md: str
    structured: dict
    created_at: datetime


class ResearchEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_type: str
    article_id: UUID | None
    cluster_id: UUID | None
    card_id: UUID | None
    event_id: UUID | None
    title: str
    url: str | None
    published_at: datetime | None
    retrieved_at: datetime | None
    claim: str
    metric_name: str | None
    metric_value: str | None
    metric_unit: str | None
    confidence: str


class ResearchAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: str
    checks: dict
    notes: str | None
    created_at: datetime


class ResearchExportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    format: str
    file_path: str
    created_at: datetime


class ResearchReportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    report_type: str
    subject_name: str
    ticker: str | None
    market: str | None
    title: str
    status: str
    recommendation: str | None
    confidence: str | None
    created_at: datetime
    updated_at: datetime


class ResearchReportDetail(ResearchReportSummary):
    brief: dict
    structured: dict
    body_md: str | None
    error: str | None
    generated_at: datetime | None
    agent_outputs: list[ResearchAgentOutputOut] = []
    evidence_items: list[ResearchEvidenceOut] = []
    audits: list[ResearchAuditOut] = []
    exports: list[ResearchExportOut] = []
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/web/test_research_schemas.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/web/schemas.py tests/web/test_research_schemas.py
git commit -m "feat(research): add research API schemas"
```

---

### Task 3: Add Research Repository

**Files:**
- Create: `src/step2quant/research/__init__.py`
- Create: `src/step2quant/research/repository.py`
- Test: `tests/research/test_repository.py`

**Step 1: Write failing repository tests**

Create `tests/research/test_repository.py`:

```python
from step2quant.research import repository


def test_create_and_get_report(session):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={"horizon": "3-5y"},
    )
    session.commit()

    loaded = repository.get_report(session, report.id)

    assert loaded is not None
    assert loaded.title == "Tencent 投资研究报告"
    assert loaded.status == "draft"


def test_list_reports_orders_newest_first(session):
    older = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Older",
        ticker=None,
        market=None,
        title=None,
        brief={},
    )
    newer = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Newer",
        ticker=None,
        market=None,
        title=None,
        brief={},
    )
    session.flush()
    newer.title = "Newer Updated"
    session.commit()

    reports = repository.list_reports(session)

    assert [r.id for r in reports] == [newer.id, older.id]
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_repository.py -q
```

Expected: FAIL because module does not exist.

**Step 3: Implement repository**

Create `src/step2quant/research/__init__.py`:

```python
"""Research report workbench domain."""
```

Create `src/step2quant/research/repository.py`:

```python
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from step2quant.core.models import ResearchReport


def default_report_title(subject_name: str) -> str:
    return f"{subject_name} 投资研究报告"


def create_report(
    s: Session,
    *,
    report_type: str,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    title: str | None,
    brief: dict,
) -> ResearchReport:
    report = ResearchReport(
        report_type=report_type,
        subject_name=subject_name,
        ticker=ticker,
        market=market,
        title=title or default_report_title(subject_name),
        brief=brief,
        status="draft",
    )
    s.add(report)
    return report


def get_report(s: Session, report_id: UUID) -> ResearchReport | None:
    return s.scalars(
        select(ResearchReport)
        .where(ResearchReport.id == report_id)
        .options(
            selectinload(ResearchReport.agent_outputs),
            selectinload(ResearchReport.evidence_items),
            selectinload(ResearchReport.audits),
        )
    ).first()


def list_reports(s: Session, *, limit: int = 50, offset: int = 0) -> list[ResearchReport]:
    return list(
        s.scalars(
            select(ResearchReport)
            .order_by(ResearchReport.updated_at.desc(), ResearchReport.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_repository.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/research tests/research/test_repository.py
git commit -m "feat(research): add report repository"
```

---

### Task 4: Add Agent Registry And Structured Output Contract

**Files:**
- Create: `src/step2quant/research/agents.py`
- Test: `tests/research/test_agents.py`

**Step 1: Write failing tests**

Create `tests/research/test_agents.py`:

```python
from step2quant.research.agents import AGENT_REGISTRY, persona_agents, specialist_agents


def test_agent_registry_keeps_source_project_mapping():
    assert AGENT_REGISTRY["business_quality"].source_project == "ai-berkshire"
    assert AGENT_REGISTRY["buffett_persona"].source_project == "ai-hedge-fund"
    assert AGENT_REGISTRY["report_auditor"].source_project == "financial-services"
    assert AGENT_REGISTRY["market_sentiment"].role == "specialist"


def test_specialists_and_personas_are_separate():
    assert "business_quality" in [agent.key for agent in specialist_agents()]
    assert "buffett_persona" in [agent.key for agent in persona_agents()]
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_agents.py -q
```

Expected: FAIL because `agents.py` does not exist.

**Step 3: Implement registry**

Create `src/step2quant/research/agents.py`:

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResearchAgentSpec:
    key: str
    role: str
    display_name: str
    source_project: str
    mandate: str


AGENT_REGISTRY: dict[str, ResearchAgentSpec] = {
    "evidence_analyst": ResearchAgentSpec(
        key="evidence_analyst",
        role="specialist",
        display_name="证据分析师",
        source_project="step2quant",
        mandate="整理本地文章、信号、知识卡和事件，区分事实、推断和缺口。",
    ),
    "business_quality": ResearchAgentSpec(
        key="business_quality",
        role="specialist",
        display_name="生意质量分析师",
        source_project="ai-berkshire",
        mandate="按段永平/巴菲特框架分析生意本质、护城河、复购、定价权。",
    ),
    "financial_valuation": ResearchAgentSpec(
        key="financial_valuation",
        role="specialist",
        display_name="财务估值分析师",
        source_project="financial-services",
        mandate="按机构研报标准列出财务质量、估值框架、缺失数据和待验证假设。",
    ),
    "risk_red_team": ResearchAgentSpec(
        key="risk_red_team",
        role="specialist",
        display_name="风险红队",
        source_project="ai-berkshire",
        mandate="按芒格式逆向思考列出失败路径、反方论点和否决项。",
    ),
    "market_sentiment": ResearchAgentSpec(
        key="market_sentiment",
        role="specialist",
        display_name="市场情绪分析师",
        source_project="ai-hedge-fund",
        mandate="分析最近新闻 tone、分析师预期变化、关注度、价格/成交量语境和拥挤叙事风险。",
    ),
    "buffett_persona": ResearchAgentSpec(
        key="buffett_persona",
        role="persona",
        display_name="Buffett 视角",
        source_project="ai-hedge-fund",
        mandate="评估是否是好生意、好管理层、好价格。",
    ),
    "munger_persona": ResearchAgentSpec(
        key="munger_persona",
        role="persona",
        display_name="Munger 视角",
        source_project="ai-hedge-fund",
        mandate="强调反过来想、避免愚蠢、识别不可承受风险。",
    ),
    "graham_persona": ResearchAgentSpec(
        key="graham_persona",
        role="persona",
        display_name="Graham 视角",
        source_project="ai-hedge-fund",
        mandate="关注安全边际、资产质量、低估和下行保护。",
    ),
    "damodaran_persona": ResearchAgentSpec(
        key="damodaran_persona",
        role="persona",
        display_name="Damodaran 视角",
        source_project="ai-hedge-fund",
        mandate="把故事转成数字，检查估值叙事是否自洽。",
    ),
    "report_writer": ResearchAgentSpec(
        key="report_writer",
        role="synthesis",
        display_name="主笔",
        source_project="ai-berkshire",
        mandate="把所有结构化输出合成中文 Markdown 深度报告。",
    ),
    "report_auditor": ResearchAgentSpec(
        key="report_auditor",
        role="audit",
        display_name="报告审计员",
        source_project="financial-services",
        mandate="检查来源、缺口、结论一致性和发布前风险提示。",
    ),
}


def specialist_agents() -> list[ResearchAgentSpec]:
    return [agent for agent in AGENT_REGISTRY.values() if agent.role == "specialist"]


def persona_agents() -> list[ResearchAgentSpec]:
    return [agent for agent in AGENT_REGISTRY.values() if agent.role == "persona"]
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_agents.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/research/agents.py tests/research/test_agents.py
git commit -m "feat(research): define research agent registry"
```

---

### Task 5: Add External Evidence Provider Layer

**Files:**
- Create: `src/step2quant/research/evidence.py`
- Test: `tests/research/test_evidence.py`

**Behavior:**
- External evidence is primary.
- Local `step2Quant` articles/cards/events are optional context and must be labeled `local_context`.
- Every evidence item stores `source_type`, `title`, `url`, `claim`, `retrieved_at`, `published_at`, `confidence`, and optional metric fields.
- MVP uses provider interfaces and deterministic fake providers in tests; real web/search adapters can be added behind the same interface.

**Step 1: Write failing tests**

Create `tests/research/test_evidence.py`:

```python
from datetime import UTC, datetime

from step2quant.research.evidence import (
    EvidenceCandidate,
    FakeEvidenceProvider,
    collect_external_evidence,
)


def test_collect_external_evidence_uses_provider_results_before_local_context():
    provider = FakeEvidenceProvider(
        [
            EvidenceCandidate(
                source_type="official_filing",
                title="Tencent 2025 Annual Results",
                url="https://example.com/tencent-2025-results",
                claim="Tencent disclosed 2025 annual revenue and profit.",
                published_at=datetime(2026, 3, 20, tzinfo=UTC),
                retrieved_at=datetime(2026, 6, 25, tzinfo=UTC),
                confidence="high",
            ),
            EvidenceCandidate(
                source_type="sentiment_news",
                title="Analysts discuss Tencent AI spending",
                url="https://example.com/tencent-ai-spending",
                claim="Recent headlines focus on AI capex and margin pressure.",
                published_at=datetime(2026, 6, 20, tzinfo=UTC),
                retrieved_at=datetime(2026, 6, 25, tzinfo=UTC),
                confidence="medium",
            ),
        ]
    )

    items = collect_external_evidence(
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        providers=[provider],
        include_local_context=False,
    )

    assert [item.source_type for item in items] == ["official_filing", "sentiment_news"]
    assert items[0].confidence == "high"
    assert items[0].url.startswith("https://")
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_evidence.py -q
```

Expected: FAIL because `evidence.py` does not exist.

**Step 3: Implement provider interface**

Create `src/step2quant/research/evidence.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class EvidenceCandidate:
    source_type: str
    title: str
    claim: str
    url: str | None = None
    article_id: UUID | None = None
    cluster_id: UUID | None = None
    card_id: UUID | None = None
    event_id: UUID | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    confidence: str = "medium"
    metric_name: str | None = None
    metric_value: str | None = None
    metric_unit: str | None = None


class EvidenceProvider(Protocol):
    def search(self, *, subject_name: str, ticker: str | None, market: str | None) -> list[EvidenceCandidate]:
        ...


class FakeEvidenceProvider:
    def __init__(self, items: list[EvidenceCandidate]) -> None:
        self.items = items

    def search(self, *, subject_name: str, ticker: str | None, market: str | None) -> list[EvidenceCandidate]:
        return self.items


def collect_external_evidence(
    *,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    providers: list[EvidenceProvider],
    include_local_context: bool = True,
) -> list[EvidenceCandidate]:
    items: list[EvidenceCandidate] = []
    now = datetime.now(UTC)
    for provider in providers:
        for item in provider.search(subject_name=subject_name, ticker=ticker, market=market):
            retrieved_at = item.retrieved_at or now
            items.append(
                EvidenceCandidate(
                    source_type=item.source_type,
                    title=item.title,
                    claim=item.claim,
                    url=item.url,
                    article_id=item.article_id,
                    cluster_id=item.cluster_id,
                    card_id=item.card_id,
                    event_id=item.event_id,
                    published_at=item.published_at,
                    retrieved_at=retrieved_at,
                    confidence=item.confidence,
                    metric_name=item.metric_name,
                    metric_value=item.metric_value,
                    metric_unit=item.metric_unit,
                )
            )
    return items
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_evidence.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/research/evidence.py tests/research/test_evidence.py
git commit -m "feat(research): add external evidence provider layer"
```

---

### Task 6: Add Deterministic MVP Report Generator

**Files:**
- Create: `src/step2quant/research/generator.py`
- Test: `tests/research/test_generator.py`

**Step 1: Write failing generator test**

Create `tests/research/test_generator.py`:

```python
from step2quant.research import repository
from step2quant.research.generator import generate_report


def test_generate_report_creates_agent_outputs_audit_and_markdown(session):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={"horizon": "3-5y"},
    )
    session.commit()

    generated = generate_report(session, report.id, user_notes="关注微信生态和AI投入")
    session.commit()

    assert generated.status == "ready"
    assert generated.recommendation in {"buy", "watch", "avoid", "insufficient_data"}
    assert "## 一句话结论" in generated.body_md
    assert "## 多 Agent 分歧表" in generated.body_md
    assert generated.agent_outputs
    assert generated.audits
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_generator.py -q
```

Expected: FAIL because `generator.py` does not exist.

**Step 3: Implement deterministic generator**

Create `src/step2quant/research/generator.py`:

```python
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
from step2quant.research.evidence import EvidenceCandidate, FakeEvidenceProvider, collect_external_evidence
from step2quant.research.repository import get_report


def _recommendation_from_evidence(evidence: list[EvidenceCandidate]) -> tuple[str, str]:
    if not evidence:
        return "insufficient_data", "low"
    if len(evidence) < 3:
        return "watch", "medium"
    return "watch", "medium"


def _agent_markdown(report: ResearchReport, agent_key: str, evidence_count: int) -> str:
    spec = AGENT_REGISTRY[agent_key]
    if agent_key == "evidence_analyst":
        return f"已找到 {evidence_count} 条外部证据。资料不足处必须留白，不得编造财务数据。"
    if agent_key == "market_sentiment":
        return "市场情绪初步观点：单独呈现新闻 tone、关注度和拥挤叙事风险，不直接替代基本面判断。"
    if agent_key == "report_auditor":
        return "审计重点：来源完整性、关键数字缺口、结论与证据是否一致。"
    return f"{spec.display_name} 初步观点：围绕 {report.subject_name} 的 {spec.mandate}"


def _assemble_markdown(report: ResearchReport, evidence: list[EvidenceCandidate]) -> str:
    evidence_rows = "\n".join(
        f"| {idx + 1} | {item.title} | {item.claim} | {item.confidence} |"
        for idx, item in enumerate(evidence)
    ) or "| - | 暂无外部证据 | 需要补充财报、公告、数据源和行业资料 | low |"

    agent_rows = "\n".join(
        f"| {output.agent_key} | {output.source_project} | {output.conclusion or '-'} | {output.confidence} |"
        for output in report.agent_outputs
    )

    return f"""# {report.title}

## 一句话结论

当前结论：{report.recommendation or "insufficient_data"}。本报告为外部证据驱动的初稿，缺失的财务与估值数据必须在发布前补齐。

## 关键信息

| 字段 | 内容 |
|---|---|
| 公司 | {report.subject_name} |
| 代码 | {report.ticker or "-"} |
| 市场 | {report.market or "-"} |
| 置信度 | {report.confidence or "low"} |

## 证据台账

| # | 来源标题 | 可支持的主张 | 置信度 |
|---|---|---|---|
{evidence_rows}

## 生意本质

待 AI specialist 扩展：收入结构、用户价值、复购/留存、定价权和护城河。

## 财务与估值

MVP 不编造财务数据。后续任务接入 DCF/comps/三情景估值模块。

## 市场情绪与催化剂

市场情绪只用于解释当前市场预期、争议和短期催化剂，不直接决定长期投资评级。报告必须标注情绪数据窗口和检索日期。

## 风险与否决项

待风险红队扩展：监管、竞争、管理层、周期、技术替代、估值假设失效。

## 多 Agent 分歧表

| Agent | 来源项目 | 结论 | 置信度 |
|---|---|---|---|
{agent_rows}

## 发布前审计

- 每个关键数字必须有来源、日期、口径。
- 缺失财务数据时，最终建议不得升级为买入。
- 结论必须区分事实、推断和假设。
"""


def generate_report(
    s: Session,
    report_id: UUID,
    *,
    user_notes: str | None = None,
) -> ResearchReport:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")

    report.status = "generating"
    report.error = None
    s.flush()

    evidence = collect_external_evidence(
        subject_name=report.subject_name,
        ticker=report.ticker,
        market=report.market,
        providers=[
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
        ],
        include_local_context=False,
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

    recommendation, confidence = _recommendation_from_evidence(evidence)
    report.recommendation = recommendation
    report.confidence = confidence

    report.agent_outputs.clear()
    for agent_key, spec in AGENT_REGISTRY.items():
        conclusion = recommendation if spec.role in {"synthesis", "audit"} else "watch"
        report.agent_outputs.append(
            ResearchAgentOutput(
                agent_key=agent_key,
                role=spec.role,
                source_project=spec.source_project,
                conclusion=conclusion,
                score=None,
                confidence=confidence,
                content_md=_agent_markdown(report, agent_key, len(evidence)),
                structured={"mandate": spec.mandate, "user_notes": user_notes},
            )
        )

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
    report.body_md = _assemble_markdown(report, evidence)
    report.structured = {"user_notes": user_notes, "evidence_count": len(evidence)}
    report.status = "ready"
    report.generated_at = datetime.now(UTC)
    return report
```

**Step 4: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_generator.py -q
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/step2quant/research/generator.py tests/research/test_generator.py
git commit -m "feat(research): generate MVP research reports"
```

---

### Task 7: Add Research API Endpoints

**Files:**
- Modify: `src/step2quant/web/api.py`
- Test: `tests/web/test_research_api.py`

**Step 1: Write failing API tests**

Create `tests/web/test_research_api.py`:

```python
def test_create_list_get_and_generate_research_report(client):
    create = client.post(
        "/api/research/reports",
        json={"subject_name": "Tencent", "ticker": "0700", "market": "HK"},
    )
    assert create.status_code == 201, create.text
    report = create.json()
    assert report["status"] == "draft"

    listed = client.get("/api/research/reports").json()
    assert [item["id"] for item in listed] == [report["id"]]

    generated = client.post(
        f"/api/research/reports/{report['id']}/generate",
        json={"user_notes": "关注微信生态"},
    )
    assert generated.status_code == 200, generated.text
    detail = generated.json()
    assert detail["status"] == "ready"
    assert "## 一句话结论" in detail["body_md"]
    assert detail["agent_outputs"]
    assert detail["audits"]

    fetched = client.get(f"/api/research/reports/{report['id']}").json()
    assert fetched["id"] == report["id"]
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/web/test_research_api.py -q
```

Expected: FAIL with 404 for `/api/research/reports`.

**Step 3: Add router imports**

In `src/step2quant/web/api.py`, import:

```python
from step2quant.research import generator as research_generator
from step2quant.research import repository as research_repo
```

Add schema imports:

```python
ResearchReportCreate,
ResearchReportDetail,
ResearchReportGenerate,
ResearchReportSummary,
```

**Step 4: Add router**

Add near other routers:

```python
research = APIRouter(prefix="/api/research", tags=["research"])


@research.get("/reports", response_model=list[ResearchReportSummary])
def list_research_reports(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    s: Session = Depends(get_session),
):
    return research_repo.list_reports(s, limit=limit, offset=offset)


@research.post("/reports", response_model=ResearchReportDetail, status_code=201)
def create_research_report(payload: ResearchReportCreate, s: Session = Depends(get_session)):
    report = research_repo.create_report(
        s,
        report_type=payload.report_type,
        subject_name=payload.subject_name,
        ticker=payload.ticker,
        market=payload.market,
        title=payload.title,
        brief=payload.brief,
    )
    s.flush()
    return research_repo.get_report(s, report.id)


@research.get("/reports/{report_id}", response_model=ResearchReportDetail)
def get_research_report(report_id: UUID, s: Session = Depends(get_session)):
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    return report


@research.post("/reports/{report_id}/generate", response_model=ResearchReportDetail)
def generate_research_report(
    report_id: UUID,
    payload: ResearchReportGenerate,
    s: Session = Depends(get_session),
):
    try:
        report = research_generator.generate_report(s, report_id, user_notes=payload.user_notes)
    except ValueError:
        raise HTTPException(status_code=404, detail="research report not found")
    s.flush()
    return research_repo.get_report(s, report.id)
```

At app construction, include:

```python
app.include_router(research)
```

Place it beside the existing router registrations.

**Step 5: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/web/test_research_api.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add src/step2quant/web/api.py tests/web/test_research_api.py
git commit -m "feat(research): expose research report API"
```

---

### Task 7A: Add Markdown, DOCX, And PPT Export Service

**Files:**
- Modify: `pyproject.toml`
- Create: `src/step2quant/research/exporter.py`
- Modify: `src/step2quant/web/api.py`
- Test: `tests/research/test_exporter.py`
- Test: `tests/web/test_research_export_api.py`

**Behavior:**
- Markdown is the canonical report body.
- `md` export writes the existing Markdown to disk.
- `docx` export creates a readable Word document from report headings/paragraphs/tables in a simple first version.
- `pptx` export creates a concise slide deck outline: title, conclusion, key evidence, agent disagreement, risks, audit.
- UI should download artifacts through API endpoints; generated files are recorded in `research_exports`.

**Step 1: Add dependencies**

In `pyproject.toml`:

```toml
"python-docx>=1.1",
"python-pptx>=0.6.23",
```

**Step 2: Write failing exporter test**

Create `tests/research/test_exporter.py`:

```python
from pathlib import Path

from step2quant.research import repository
from step2quant.research.exporter import export_report
from step2quant.research.generator import generate_report


def test_export_report_writes_md_docx_and_pptx(session, tmp_path):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={},
    )
    session.commit()
    report = generate_report(session, report.id)
    session.commit()

    md = export_report(session, report.id, "md", output_dir=tmp_path)
    docx = export_report(session, report.id, "docx", output_dir=tmp_path)
    pptx = export_report(session, report.id, "pptx", output_dir=tmp_path)
    session.commit()

    assert Path(md.file_path).suffix == ".md"
    assert Path(docx.file_path).suffix == ".docx"
    assert Path(pptx.file_path).suffix == ".pptx"
    assert Path(md.file_path).exists()
    assert Path(docx.file_path).exists()
    assert Path(pptx.file_path).exists()
```

**Step 3: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_exporter.py -q
```

Expected: FAIL because `exporter.py` does not exist.

**Step 4: Implement exporter**

Create `src/step2quant/research/exporter.py`:

```python
from __future__ import annotations

from pathlib import Path
from uuid import UUID

from docx import Document
from pptx import Presentation
from pptx.util import Inches
from sqlalchemy.orm import Session

from step2quant.core.models import ResearchExport
from step2quant.research.repository import get_report


def _safe_name(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value).strip("_")


def export_report(
    s: Session,
    report_id: UUID,
    format: str,
    *,
    output_dir: Path,
) -> ResearchExport:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")
    if not report.body_md:
        raise ValueError("report has no Markdown body")
    if format not in {"md", "docx", "pptx"}:
        raise ValueError(f"unsupported export format: {format}")

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{_safe_name(report.title)}.{format}"

    if format == "md":
        path.write_text(report.body_md, encoding="utf-8")
    elif format == "docx":
        doc = Document()
        for line in report.body_md.splitlines():
            if line.startswith("# "):
                doc.add_heading(line[2:].strip(), level=1)
            elif line.startswith("## "):
                doc.add_heading(line[3:].strip(), level=2)
            elif line.strip() and not line.startswith("|"):
                doc.add_paragraph(line.strip())
        doc.save(path)
    else:
        deck = Presentation()
        title_slide = deck.slides.add_slide(deck.slide_layouts[0])
        title_slide.shapes.title.text = report.title
        title_slide.placeholders[1].text = f"{report.subject_name} · {report.ticker or '-'} · {report.market or '-'}"
        for heading in ["一句话结论", "证据台账", "市场情绪", "多 Agent 分歧", "风险与否决项"]:
            slide = deck.slides.add_slide(deck.slide_layouts[1])
            slide.shapes.title.text = heading
            slide.placeholders[1].text = "详见 Markdown 正文。"
        deck.save(path)

    existing = next((item for item in report.exports if item.format == format), None)
    if existing is not None:
        existing.file_path = str(path)
        return existing
    export = ResearchExport(report_id=report.id, format=format, file_path=str(path))
    s.add(export)
    return export
```

**Step 5: Add export API**

In `src/step2quant/web/api.py` import:

```python
from step2quant.research.exporter import export_report
```

Add endpoint:

```python
@research.post("/reports/{report_id}/exports/{format}", response_model=ResearchReportDetail)
def create_research_export(report_id: UUID, format: str, s: Session = Depends(get_session)):
    output_dir = Path("tmp/research_exports")
    try:
        export_report(s, report_id, format, output_dir=output_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    s.flush()
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    return report


@research.get("/reports/{report_id}/exports/{format}")
def download_research_export(report_id: UUID, format: str, s: Session = Depends(get_session)):
    report = research_repo.get_report(s, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="research report not found")
    export = next((item for item in report.exports if item.format == format), None)
    if export is None:
        raise HTTPException(status_code=404, detail="export not found")
    return FileResponse(export.file_path, filename=Path(export.file_path).name)
```

**Step 6: Write API test**

Create `tests/web/test_research_export_api.py`:

```python
def test_create_export_after_generating_report(client):
    created = client.post("/api/research/reports", json={"subject_name": "Tencent"}).json()
    client.post(f"/api/research/reports/{created['id']}/generate", json={})

    exported = client.post(f"/api/research/reports/{created['id']}/exports/md")

    assert exported.status_code == 200, exported.text
    assert exported.json()["exports"][0]["format"] == "md"
```

**Step 7: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_exporter.py tests/web/test_research_export_api.py -q
```

Expected: PASS.

**Step 8: Commit**

```bash
git add pyproject.toml src/step2quant/research/exporter.py src/step2quant/web/api.py tests/research/test_exporter.py tests/web/test_research_export_api.py
git commit -m "feat(research): add report exports"
```

---

### Task 8: Add Research CLI

**Files:**
- Modify: `pyproject.toml`
- Create: `src/step2quant/research/cli.py`
- Test: `tests/research/test_cli.py`

**Step 1: Write failing CLI test**

Create `tests/research/test_cli.py`:

```python
from click.testing import CliRunner

from step2quant.research.cli import main


def test_research_cli_help():
    result = CliRunner().invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "create" in result.output
    assert "generate" in result.output
```

**Step 2: Verify RED**

Run:

```bash
.venv/bin/pytest tests/research/test_cli.py -q
```

Expected: FAIL because CLI does not exist.

**Step 3: Implement CLI skeleton**

Create `src/step2quant/research/cli.py`:

```python
from __future__ import annotations

from uuid import UUID

import click
from sqlalchemy.orm import Session

from step2quant.core.config import load_settings
from step2quant.core.db import create_engine_from_url
from step2quant.research.generator import generate_report
from step2quant.research.repository import create_report


def _session() -> Session:
    engine = create_engine_from_url(load_settings().db_url)
    return Session(engine)


@click.group()
def main() -> None:
    """Research workbench commands."""


@main.command()
@click.option("--subject", "subject_name", required=True)
@click.option("--ticker", default=None)
@click.option("--market", default=None)
def create(subject_name: str, ticker: str | None, market: str | None) -> None:
    """Create a draft research report."""
    with _session() as s:
        report = create_report(
            s,
            report_type="company_deep_dive",
            subject_name=subject_name,
            ticker=ticker,
            market=market,
            title=None,
            brief={},
        )
        s.commit()
        click.echo(str(report.id))


@main.command()
@click.argument("report_id")
def generate(report_id: str) -> None:
    """Generate a research report."""
    with _session() as s:
        report = generate_report(s, UUID(report_id), user_notes=None)
        s.commit()
        click.echo(report.status)
```

**Step 4: Add script entry point**

In `pyproject.toml`:

```toml
step2quant-research  = "step2quant.research.cli:main"
```

**Step 5: Verify GREEN**

Run:

```bash
.venv/bin/pytest tests/research/test_cli.py -q
```

Expected: PASS.

**Step 6: Commit**

```bash
git add pyproject.toml src/step2quant/research/cli.py tests/research/test_cli.py
git commit -m "feat(research): add research CLI"
```

---

### Task 9: Add Frontend API Methods

**Files:**
- Modify: `frontend/src/api.js`
- Test: `frontend/src/__tests__/research-api.test.js`

**Step 1: Write failing frontend API test**

Create `frontend/src/__tests__/research-api.test.js`:

```javascript
import { describe, expect, it, vi } from 'vitest'
import { api } from '../api'

describe('research api wrapper', () => {
  it('creates and generates research reports', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
    fetchMock
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'r1' }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'r1', status: 'ready' }), { status: 200 }))

    await api.createResearchReport({ subject_name: 'Tencent' })
    await api.generateResearchReport('r1', { user_notes: '关注AI' })
    await api.createResearchExport('r1', 'docx')

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/research/reports',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      '/api/research/reports/r1/generate',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      '/api/research/reports/r1/exports/docx',
      expect.objectContaining({ method: 'POST' }),
    )

    fetchMock.mockRestore()
  })
})
```

**Step 2: Verify RED**

Run:

```bash
cd frontend && npm test -- research-api.test.js
```

Expected: FAIL because `createResearchReport` and `generateResearchReport` do not exist.

**Step 3: Add methods**

Modify `frontend/src/api.js`:

```javascript
  researchReports: (params = {}) => request(`/research/reports${query(params)}`),
  createResearchReport: (body) => request('/research/reports', { method: 'POST', body: JSON.stringify(body) }),
  getResearchReport: (id) => request(`/research/reports/${id}`),
  generateResearchReport: (id, body = {}) => request(`/research/reports/${id}/generate`, { method: 'POST', body: JSON.stringify(body) }),
  createResearchExport: (id, format) => request(`/research/reports/${id}/exports/${format}`, { method: 'POST' }),
  researchExportUrl: (id, format) => `/api/research/reports/${id}/exports/${format}`,
```

**Step 4: Verify GREEN**

Run:

```bash
cd frontend && npm test -- research-api.test.js
```

Expected: PASS.

**Step 5: Commit**

```bash
git add frontend/src/api.js frontend/src/__tests__/research-api.test.js
git commit -m "feat(research): add frontend research API methods"
```

---

### Task 10: Add Research Workbench List/Create UI

**Files:**
- Modify: `frontend/src/router.js`
- Modify: `frontend/src/App.vue`
- Create: `frontend/src/views/ResearchWorkbench.vue`
- Test: `frontend/src/__tests__/research-workbench-ui.test.js`

**Step 1: Write failing UI test**

Create `frontend/src/__tests__/research-workbench-ui.test.js`:

```javascript
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResearchWorkbench from '../views/ResearchWorkbench.vue'

vi.mock('@/api', () => ({
  api: {
    researchReports: vi.fn(),
    createResearchReport: vi.fn(),
  },
}))

const { api } = await import('@/api')

beforeEach(() => {
  vi.clearAllMocks()
  api.researchReports.mockResolvedValue([
    {
      id: 'r1',
      title: 'Tencent 投资研究报告',
      subject_name: 'Tencent',
      ticker: '0700',
      market: 'HK',
      status: 'draft',
      recommendation: null,
      confidence: null,
      updated_at: '2026-06-25T00:00:00Z',
    },
  ])
  api.createResearchReport.mockResolvedValue({ id: 'r2' })
})

describe('ResearchWorkbench', () => {
  it('lists research reports and creates a draft', async () => {
    const wrapper = mount(ResearchWorkbench, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Tencent 投资研究报告')

    await wrapper.find('input[name="subject_name"]').setValue('Meituan')
    await wrapper.find('input[name="ticker"]').setValue('3690')
    await wrapper.find('input[name="market"]').setValue('HK')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.createResearchReport).toHaveBeenCalledWith({
      report_type: 'company_deep_dive',
      subject_name: 'Meituan',
      ticker: '3690',
      market: 'HK',
      brief: {},
    })
  })
})
```

**Step 2: Verify RED**

Run:

```bash
cd frontend && npm test -- research-workbench-ui.test.js
```

Expected: FAIL because `ResearchWorkbench.vue` does not exist.

**Step 3: Add route and nav**

In `frontend/src/router.js` add:

```javascript
{ path: '/research', name: 'research', component: () => import('./views/ResearchWorkbench.vue') },
```

In `frontend/src/App.vue` nav add:

```vue
<RouterLink to="/research">投研工作台</RouterLink>
```

**Step 4: Create UI**

Create `frontend/src/views/ResearchWorkbench.vue`:

```vue
<script setup>
import { onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '@/api'

const reports = ref([])
const error = ref('')
const form = reactive({
  subject_name: '',
  ticker: '',
  market: '',
})

async function loadReports() {
  reports.value = await api.researchReports()
}

async function createReport() {
  error.value = ''
  try {
    await api.createResearchReport({
      report_type: 'company_deep_dive',
      subject_name: form.subject_name,
      ticker: form.ticker || null,
      market: form.market || null,
      brief: {},
    })
    form.subject_name = ''
    form.ticker = ''
    form.market = ''
    await loadReports()
  } catch (err) {
    error.value = err.message
  }
}

onMounted(loadReports)
</script>

<template>
  <section class="research-page">
    <header class="page-head">
      <div>
        <h1>投研工作台</h1>
        <p>生成可审计的中文投研报告：外部证据、市场情绪、多 Agent 分歧、最终 Markdown 报告。</p>
      </div>
    </header>

    <form class="report-form" @submit.prevent="createReport">
      <input name="subject_name" v-model="form.subject_name" placeholder="公司名称，例如 Tencent" required>
      <input name="ticker" v-model="form.ticker" placeholder="代码，例如 0700">
      <input name="market" v-model="form.market" placeholder="市场，例如 HK">
      <button type="submit">新建报告</button>
    </form>
    <p v-if="error" class="error">{{ error }}</p>

    <div class="report-list">
      <article v-for="report in reports" :key="report.id" class="report-card">
        <h2><RouterLink :to="`/research/${report.id}`">{{ report.title }}</RouterLink></h2>
        <p>{{ report.subject_name }} · {{ report.ticker || '-' }} · {{ report.market || '-' }}</p>
        <p>状态：{{ report.status }} · 建议：{{ report.recommendation || '-' }} · 置信度：{{ report.confidence || '-' }}</p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.research-page { max-width: 1120px; margin: 0 auto; }
.page-head { margin-bottom: 20px; }
.page-head h1 { margin: 0 0 8px; font-size: 28px; }
.page-head p { margin: 0; color: #5f6368; }
.report-form { display: grid; grid-template-columns: 2fr 1fr 1fr auto; gap: 10px; margin-bottom: 20px; }
.report-form input { padding: 10px 12px; border: 1px solid #d7d7d7; border-radius: 6px; }
.report-form button { padding: 10px 14px; border: 0; border-radius: 6px; background: #1f2937; color: white; cursor: pointer; }
.report-list { display: grid; gap: 12px; }
.report-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 14px; }
.report-card h2 { margin: 0 0 8px; font-size: 18px; }
.report-card p { margin: 4px 0; color: #4b5563; }
.error { color: #b91c1c; }
@media (max-width: 760px) {
  .report-form { grid-template-columns: 1fr; }
}
</style>
```

**Step 5: Verify GREEN**

Run:

```bash
cd frontend && npm test -- research-workbench-ui.test.js
```

Expected: PASS.

**Step 6: Commit**

```bash
git add frontend/src/router.js frontend/src/App.vue frontend/src/views/ResearchWorkbench.vue frontend/src/__tests__/research-workbench-ui.test.js
git commit -m "feat(research): add research workbench UI"
```

---

### Task 11: Add Research Report Detail UI

**Files:**
- Modify: `frontend/src/router.js`
- Create: `frontend/src/views/ResearchReportDetail.vue`
- Test: `frontend/src/__tests__/research-report-detail-ui.test.js`

**Step 1: Write failing UI test**

Create `frontend/src/__tests__/research-report-detail-ui.test.js`:

```javascript
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResearchReportDetail from '../views/ResearchReportDetail.vue'

vi.mock('@/api', () => ({
  api: {
    getResearchReport: vi.fn(),
    generateResearchReport: vi.fn(),
    createResearchExport: vi.fn(),
    researchExportUrl: vi.fn(),
  },
}))

const { api } = await import('@/api')

const report = {
  id: 'r1',
  title: 'Tencent 投资研究报告',
  subject_name: 'Tencent',
  ticker: '0700',
  market: 'HK',
  status: 'draft',
  recommendation: null,
  confidence: null,
  body_md: null,
  agent_outputs: [],
  evidence_items: [],
  audits: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  api.getResearchReport.mockResolvedValue(report)
  api.generateResearchReport.mockResolvedValue({
    ...report,
    status: 'ready',
    recommendation: 'watch',
    body_md: '# Tencent 投资研究报告\n\n## 一句话结论\n\n观察。',
    agent_outputs: [{ id: 'a1', agent_key: 'buffett_persona', content_md: '好公司。' }],
    evidence_items: [{ id: 'e1', title: 'Annual report', claim: '收入增长。' }],
    audits: [{ id: 'u1', status: 'warn', notes: '缺财务模型。' }],
    exports: [{ id: 'x1', format: 'docx', file_path: 'tmp/tencent.docx' }],
  })
  api.createResearchExport.mockResolvedValue({ ...report, exports: [{ id: 'x1', format: 'docx' }] })
  api.researchExportUrl.mockImplementation((id, format) => `/api/research/reports/${id}/exports/${format}`)
})

describe('ResearchReportDetail', () => {
  it('generates and renders report artifacts', async () => {
    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    await wrapper.find('.generate-button').trigger('click')
    await flushPromises()

    expect(api.generateResearchReport).toHaveBeenCalledWith('r1', { user_notes: '' })
    expect(wrapper.text()).toContain('一句话结论')
    expect(wrapper.text()).toContain('buffett_persona')
    expect(wrapper.text()).toContain('Annual report')
    expect(wrapper.text()).toContain('缺财务模型')

    await wrapper.find('.export-docx').trigger('click')
    await flushPromises()

    expect(api.createResearchExport).toHaveBeenCalledWith('r1', 'docx')
  })
})
```

**Step 2: Verify RED**

Run:

```bash
cd frontend && npm test -- research-report-detail-ui.test.js
```

Expected: FAIL because detail view does not exist.

**Step 3: Add route**

In `frontend/src/router.js`:

```javascript
{ path: '/research/:id', name: 'research-detail', component: () => import('./views/ResearchReportDetail.vue'), props: true },
```

**Step 4: Create detail view**

Create `frontend/src/views/ResearchReportDetail.vue`:

```vue
<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api'
import { renderMarkdown } from '@/markdown'

const props = defineProps({ id: { type: String, required: true } })
const report = ref(null)
const userNotes = ref('')
const error = ref('')
const loading = ref(false)
const exporting = ref('')

const renderedBody = computed(() => report.value?.body_md ? renderMarkdown(report.value.body_md) : '')

async function loadReport() {
  report.value = await api.getResearchReport(props.id)
}

async function generateReport() {
  loading.value = true
  error.value = ''
  try {
    report.value = await api.generateResearchReport(props.id, { user_notes: userNotes.value })
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function exportReport(format) {
  exporting.value = format
  error.value = ''
  try {
    report.value = await api.createResearchExport(props.id, format)
    window.location.href = api.researchExportUrl(props.id, format)
  } catch (err) {
    error.value = err.message
  } finally {
    exporting.value = ''
  }
}

onMounted(loadReport)
</script>

<template>
  <section v-if="report" class="report-detail">
    <header class="detail-head">
      <div>
        <h1>{{ report.title }}</h1>
        <p>{{ report.subject_name }} · {{ report.ticker || '-' }} · {{ report.market || '-' }}</p>
        <p>状态：{{ report.status }} · 建议：{{ report.recommendation || '-' }} · 置信度：{{ report.confidence || '-' }}</p>
      </div>
      <button class="generate-button" :disabled="loading" @click="generateReport">
        {{ loading ? '生成中...' : '生成报告' }}
      </button>
      <div class="export-actions">
        <button class="export-md" :disabled="!report.body_md || exporting" @click="exportReport('md')">导出 Markdown</button>
        <button class="export-docx" :disabled="!report.body_md || exporting" @click="exportReport('docx')">导出 DOCX</button>
        <button class="export-pptx" :disabled="!report.body_md || exporting" @click="exportReport('pptx')">导出 PPT</button>
      </div>
    </header>

    <textarea v-model="userNotes" placeholder="补充关注点，例如：重点看AI投入、回购、监管风险。" />
    <p v-if="error" class="error">{{ error }}</p>

    <section class="panel">
      <h2>最终报告</h2>
      <div v-if="renderedBody" class="markdown-body" v-html="renderedBody" />
      <p v-else class="muted">尚未生成。</p>
    </section>

    <section class="panel">
      <h2>Agent 输出</h2>
      <article v-for="output in report.agent_outputs" :key="output.id" class="artifact">
        <strong>{{ output.agent_key }}</strong>
        <p>{{ output.content_md }}</p>
      </article>
    </section>

    <section class="panel">
      <h2>证据台账</h2>
      <article v-for="item in report.evidence_items" :key="item.id" class="artifact">
        <strong>{{ item.title }}</strong>
        <p>{{ item.claim }}</p>
      </article>
    </section>

    <section class="panel">
      <h2>审计</h2>
      <article v-for="audit in report.audits" :key="audit.id" class="artifact">
        <strong>{{ audit.status }}</strong>
        <p>{{ audit.notes }}</p>
      </article>
    </section>
  </section>
</template>

<style scoped>
.report-detail { max-width: 1160px; margin: 0 auto; }
.detail-head { display: flex; justify-content: space-between; gap: 20px; align-items: flex-start; margin-bottom: 16px; }
.detail-head h1 { margin: 0 0 8px; font-size: 28px; }
.detail-head p { margin: 4px 0; color: #4b5563; }
.generate-button,
.export-actions button { padding: 10px 14px; border: 0; border-radius: 6px; background: #1f2937; color: white; cursor: pointer; }
.export-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; margin-top: 10px; }
.export-actions button { background: #374151; }
textarea { width: 100%; min-height: 84px; padding: 10px; border: 1px solid #d1d5db; border-radius: 8px; margin-bottom: 16px; }
.panel { border-top: 1px solid #e5e7eb; padding: 18px 0; }
.panel h2 { margin: 0 0 12px; font-size: 20px; }
.artifact { border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.artifact p { margin: 8px 0 0; color: #374151; }
.muted { color: #6b7280; }
.error { color: #b91c1c; }
</style>
```

**Step 5: Verify GREEN**

Run:

```bash
cd frontend && npm test -- research-report-detail-ui.test.js
```

Expected: PASS.

**Step 6: Commit**

```bash
git add frontend/src/router.js frontend/src/views/ResearchReportDetail.vue frontend/src/__tests__/research-report-detail-ui.test.js
git commit -m "feat(research): add report detail UI"
```

---

### Task 12: Add Documentation And Final Verification

**Files:**
- Modify: `README.md`
- Test: existing backend/frontend tests

**Step 1: Add README section**

Add under Web console:

```markdown
## Research Workbench

The research workbench generates auditable Chinese investment research reports from
fresh external evidence. Local step2Quant articles/signals/knowledge cards can be
included as context, but they are not authoritative report evidence. It combines:

- ai-berkshire-style Chinese value-investing report structure
- ai-hedge-fund-style investor persona viewpoints
- financial-services-style source citation and audit discipline

Run the API and frontend, then open `/research`. Generate Markdown first, then use the report detail export buttons for DOCX or PPT.

```bash
uv run python -m step2quant.web
cd frontend && npm run dev
```

MVP output is Markdown with DOCX/PPT export buttons. Excel modeling and paid data-provider integrations are future phases.
```

**Step 2: Run backend tests**

Run:

```bash
.venv/bin/pytest tests/test_models_research.py tests/research tests/web/test_research_api.py tests/web/test_research_schemas.py -q
```

Expected: PASS.

**Step 3: Run frontend tests**

Run:

```bash
cd frontend && npm test -- research
```

Expected: PASS for research-related frontend tests.

**Step 4: Run lint where practical**

Run:

```bash
.venv/bin/ruff check src/step2quant/research src/step2quant/web tests/research tests/web/test_research_api.py tests/web/test_research_schemas.py
```

Expected: PASS.

**Step 5: Commit**

```bash
git add README.md
git commit -m "docs: document research workbench"
```

---

## Complete Product Boundary

### In Scope

| Area | Required Capability | Notes |
|---|---|---|
| Report workspace | Create/list/read/generate reports | First-class page inside the existing web console. |
| External evidence | Search/provider layer for filings, IR pages, financial data, news, and sentiment | Local `step2Quant` data is context only. |
| Evidence ledger | Store URL, title, source type, published/filing date, retrieval timestamp, claim, metric fields, confidence | Every report claim should be traceable. |
| Agent system | Specialist agents, investor persona agents, synthesis writer, audit agent | Structured JSON + Markdown per agent. |
| Market sentiment | Independent sentiment agent and report section | Short-lived lens, not a replacement for fundamentals. |
| Markdown report | Canonical generated report body | Stored in `research_reports.body_md`. |
| Export | Markdown, DOCX, PPT download buttons | Store artifact metadata in `research_exports`. |
| Valuation | Three-scenario valuation, reverse DCF, comparable multiples | Must cite metric sources. |
| Report types | Company deep dive, earnings update, industry funnel, IC memo, quick price-move report | Implement after the deep-dive foundation. |
| Audit | Evidence coverage, citation quality, missing data, contradiction, recommendation consistency | Audit can block export/publish later. |
| Test plan | Dedicated test document with boundaries and test cases | See `docs/plans/2026-06-25-research-workbench-test-plan.md`. |

### Out Of Scope

| Area | Reason |
|---|---|
| Trading execution | User asked for research reports only. |
| Backtesting | Explicitly excluded. |
| Real portfolio order sizing | Belongs to trading/risk module, not research report generation. |
| Paid data-provider dependency as hard requirement | The architecture should support FactSet/CapIQ/Daloopa-like providers later, but MVP must run without them. |
| Fully automated investment advice | Reports are research drafts and must show assumptions, gaps, and audit warnings. |
| Local articles as authoritative evidence | They are context, not report-grade proof. |

---

## Complete Roadmap

The initial Tasks 1-12 build the foundation: schema, API, deterministic generator, basic evidence interface, UI, and exports. The following tasks extend that foundation until the platform covers the three reference projects' report-relevant capabilities.

### Task 13: Add Provider Configuration And Source Type Registry

**Files:**
- Create: `config/research_sources.yaml`
- Create: `src/step2quant/research/source_registry.py`
- Test: `tests/research/test_source_registry.py`

**Behavior:**
- Define evidence source types: `official_filing`, `investor_relations`, `financial_data`, `news_search`, `sentiment_news`, `analyst_headline`, `local_context`.
- Define provider capabilities without hard-coding providers into the generator.
- Allow providers to be enabled/disabled per environment.

**Test Cases:**
- Loading default registry returns all required source types.
- Unknown source type raises a validation error.
- Disabled provider is not selected for a run.
- Sentiment providers are discoverable separately from financial-data providers.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_source_registry.py -q
```

**Commit:**

```bash
git add config/research_sources.yaml src/step2quant/research/source_registry.py tests/research/test_source_registry.py
git commit -m "feat(research): add evidence source registry"
```

---

### Task 14: Add Real Web Search Provider Interface

**Files:**
- Create: `src/step2quant/research/providers/__init__.py`
- Create: `src/step2quant/research/providers/web_search.py`
- Test: `tests/research/providers/test_web_search.py`

**Behavior:**
- Build query plans with current year/date anchors.
- Return normalized evidence candidates from search results.
- Do not scrape or quote full copyrighted articles; store URL/title/snippet/claim only.
- Support provider injection so tests use fake HTTP/search clients.

**Test Cases:**
- Query includes subject, ticker, market, report type, and current year.
- Search results become `EvidenceCandidate` rows with retrieval timestamp.
- Empty search results do not fail report generation; they produce audit warnings.
- Provider timeout is captured as a warning, not a crash.

**Verification:**

```bash
.venv/bin/pytest tests/research/providers/test_web_search.py -q
```

**Commit:**

```bash
git add src/step2quant/research/providers tests/research/providers/test_web_search.py
git commit -m "feat(research): add web search evidence provider"
```

---

### Task 15: Add Filings And Investor Relations Providers

**Files:**
- Create: `src/step2quant/research/providers/filings.py`
- Create: `src/step2quant/research/providers/investor_relations.py`
- Test: `tests/research/providers/test_filings.py`
- Test: `tests/research/providers/test_investor_relations.py`

**Behavior:**
- Search and normalize official filing/IR URLs.
- Extract document metadata: document title, filing/release date, source type, URL.
- For MVP, rely on search/URL metadata and optional user-provided URLs; full PDF extraction is later.

**Test Cases:**
- SEC/HKEX/IR-style result URLs map to source type `official_filing` or `investor_relations`.
- Filing date is parsed when present.
- Missing filing date leaves `published_at=None` and creates audit warning later.
- Duplicate URLs are deduplicated.

**Verification:**

```bash
.venv/bin/pytest tests/research/providers/test_filings.py tests/research/providers/test_investor_relations.py -q
```

**Commit:**

```bash
git add src/step2quant/research/providers/filings.py src/step2quant/research/providers/investor_relations.py tests/research/providers/test_filings.py tests/research/providers/test_investor_relations.py
git commit -m "feat(research): add filings and IR evidence providers"
```

---

### Task 16: Add Financial Metrics Evidence Provider

**Files:**
- Create: `src/step2quant/research/providers/financial_metrics.py`
- Test: `tests/research/providers/test_financial_metrics.py`

**Behavior:**
- Normalize financial metrics into evidence rows: revenue, net income, FCF, cash, debt, shares, market cap, PE, PS, EV/Sales.
- Store `metric_name`, `metric_value`, `metric_unit`, source URL, and confidence.
- Cross-source validation is not optional for key metrics; if fewer than two sources exist, audit must warn.

**Test Cases:**
- Metric records normalize into `EvidenceCandidate` with metric fields.
- Two matching metric sources pass cross-validation.
- Two materially different values produce a warning payload.
- Market cap can be represented as a manually verified metric: price × shares.

**Verification:**

```bash
.venv/bin/pytest tests/research/providers/test_financial_metrics.py -q
```

**Commit:**

```bash
git add src/step2quant/research/providers/financial_metrics.py tests/research/providers/test_financial_metrics.py
git commit -m "feat(research): add financial metrics evidence provider"
```

---

### Task 17: Add Sentiment Provider And Sentiment Agent

**Files:**
- Create: `src/step2quant/research/sentiment.py`
- Modify: `src/step2quant/research/agents.py`
- Test: `tests/research/test_sentiment.py`

**Behavior:**
- Aggregate short-lived sentiment evidence from news tone, analyst headlines, attention proxies, and price/volume context when available.
- Output `sentiment_label`, `score`, `drivers`, `contradictions`, `window_start`, `window_end`, and `expires_at`.
- Sentiment must be displayed separately from long-term recommendation.

**Test Cases:**
- Positive and negative evidence produce a net sentiment label.
- Conflicting evidence records contradictions.
- Sentiment expires after configured window.
- Final recommendation is not upgraded solely because sentiment is positive.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_sentiment.py -q
```

**Commit:**

```bash
git add src/step2quant/research/sentiment.py src/step2quant/research/agents.py tests/research/test_sentiment.py
git commit -m "feat(research): add market sentiment analysis"
```

---

### Task 18: Add Real LLM Agent Runner

**Files:**
- Create: `src/step2quant/research/ai.py`
- Create: `src/step2quant/research/prompts.py`
- Modify: `src/step2quant/research/generator.py`
- Test: `tests/research/test_ai_runner.py`

**Behavior:**
- Replace placeholder deterministic agent text with a provider-compatible structured AI client.
- Keep deterministic fake client for tests.
- Each agent must return structured JSON plus `content_md`.
- Invalid JSON fails that agent with a recoverable warning and does not destroy existing report.

**Agent Output Contract:**

```json
{
  "conclusion": "buy|watch|avoid|insufficient_data",
  "score": 1,
  "confidence": "low|medium|high",
  "claims": [{"claim": "...", "evidence_ids": ["..."]}],
  "risks": ["..."],
  "missing_data": ["..."],
  "content_md": "..."
}
```

**Test Cases:**
- Fake AI client output is persisted to `research_agent_outputs`.
- Malformed AI output creates failed agent output and audit warning.
- Agent cannot cite evidence IDs that do not exist.
- Synthesis agent can read prior agent outputs.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_ai_runner.py -q
```

**Commit:**

```bash
git add src/step2quant/research/ai.py src/step2quant/research/prompts.py src/step2quant/research/generator.py tests/research/test_ai_runner.py
git commit -m "feat(research): add structured AI agent runner"
```

---

### Task 19: Add Valuation Engine

**Files:**
- Create: `src/step2quant/research/valuation.py`
- Modify: `src/step2quant/research/generator.py`
- Test: `tests/research/test_valuation.py`

**Behavior:**
- Add three-scenario valuation inspired by `ai-berkshire`.
- Add reverse DCF assumption table inspired by `financial-services`.
- Add comps table support for peer multiples.
- No valuation output can be generated without metric evidence.

**Test Cases:**
- Three-scenario valuation computes target EPS and target price from EPS, growth, PE, years.
- Missing EPS blocks valuation and emits missing-data warning.
- Reverse DCF stores implied growth/discount assumptions as structured report data.
- Comps table rejects peer rows without source URL.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_valuation.py -q
```

**Commit:**

```bash
git add src/step2quant/research/valuation.py src/step2quant/research/generator.py tests/research/test_valuation.py
git commit -m "feat(research): add valuation engine"
```

---

### Task 20: Add Report Template System

**Files:**
- Create: `src/step2quant/research/templates.py`
- Create: `src/step2quant/research/templates/company_deep_dive.md.j2`
- Create: `src/step2quant/research/templates/earnings_update.md.j2`
- Create: `src/step2quant/research/templates/industry_funnel.md.j2`
- Create: `src/step2quant/research/templates/ic_memo.md.j2`
- Create: `src/step2quant/research/templates/price_move.md.j2`
- Test: `tests/research/test_templates.py`

**Behavior:**
- Move Markdown assembly out of raw f-strings into templates.
- Each report type has a required section list.
- Missing required sections cause audit warnings.

**Test Cases:**
- Company deep dive includes business, moat, financials, valuation, sentiment, risk, agent disagreement, audit.
- Earnings update includes beat/miss, guidance, estimate changes, sentiment, thesis impact.
- Industry funnel includes market map, candidate universe, screen table, top picks, reject reasons.
- IC memo includes decision request, bull/bear, valuation, key assumptions, kill criteria.
- Price-move report includes what happened, evidence, sentiment, fundamental impact, action framework.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_templates.py -q
```

**Commit:**

```bash
git add src/step2quant/research/templates.py src/step2quant/research/templates tests/research/test_templates.py
git commit -m "feat(research): add report templates"
```

---

### Task 21: Add Report Type Workflows

**Files:**
- Create: `src/step2quant/research/workflows.py`
- Modify: `src/step2quant/research/generator.py`
- Modify: `src/step2quant/web/schemas.py`
- Test: `tests/research/test_workflows.py`
- Test: `tests/web/test_research_report_types.py`

**Behavior:**
- Implement workflow presets for:
  - `company_deep_dive`
  - `earnings_update`
  - `industry_funnel`
  - `ic_memo`
  - `price_move`
- Each workflow selects report template, provider query plan, agent roster, and audit checks.

**Test Cases:**
- Creating each report type validates required brief fields.
- Earnings update requires reporting period.
- Industry funnel requires industry/theme.
- IC memo requires decision under review.
- Price-move report requires event/date or price move context.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_workflows.py tests/web/test_research_report_types.py -q
```

**Commit:**

```bash
git add src/step2quant/research/workflows.py src/step2quant/research/generator.py src/step2quant/web/schemas.py tests/research/test_workflows.py tests/web/test_research_report_types.py
git commit -m "feat(research): add report type workflows"
```

---

### Task 22: Add Full Audit Gate

**Files:**
- Create: `src/step2quant/research/audit.py`
- Modify: `src/step2quant/research/generator.py`
- Modify: `src/step2quant/research/exporter.py`
- Test: `tests/research/test_audit.py`

**Behavior:**
- Audit checks:
  - evidence count by source type
  - required official evidence present
  - financial metric cross-source coverage
  - every agent claim cites evidence or is marked assumption
  - sentiment window not expired
  - recommendation consistent with confidence and missing-data severity
  - export blocked when audit status is `fail`

**Test Cases:**
- Report without official evidence gets `warn`.
- Report with fabricated/uncited metric gets `fail`.
- Positive sentiment cannot override failed valuation evidence.
- Export is blocked when audit is `fail`.
- Export is allowed when audit is `warn` but file includes warning block.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_audit.py -q
```

**Commit:**

```bash
git add src/step2quant/research/audit.py src/step2quant/research/generator.py src/step2quant/research/exporter.py tests/research/test_audit.py
git commit -m "feat(research): add report audit gate"
```

---

### Task 23: Improve DOCX/PPT Templates

**Files:**
- Modify: `src/step2quant/research/exporter.py`
- Create: `src/step2quant/research/export_templates.py`
- Test: `tests/research/test_export_templates.py`

**Behavior:**
- DOCX has title page, table of contents placeholder, headings, tables, evidence appendix, audit appendix.
- PPT has 8-12 slides for deep dive and 4-6 slides for quick reports.
- Exports preserve warning blocks.

**Test Cases:**
- DOCX contains report title and audit warning.
- PPT contains title slide, conclusion slide, evidence slide, sentiment slide, risk slide.
- Unsupported report type export raises clear error.
- Re-export replaces prior artifact for same format.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_export_templates.py -q
```

**Commit:**

```bash
git add src/step2quant/research/exporter.py src/step2quant/research/export_templates.py tests/research/test_export_templates.py
git commit -m "feat(research): improve report export templates"
```

---

### Task 24: Add Frontend Workflow And Evidence Controls

**Files:**
- Modify: `frontend/src/views/ResearchWorkbench.vue`
- Modify: `frontend/src/views/ResearchReportDetail.vue`
- Modify: `frontend/src/api.js`
- Test: `frontend/src/__tests__/research-workflow-ui.test.js`

**Behavior:**
- Report creation form exposes report type and required brief fields.
- Detail page shows evidence by source type.
- Detail page shows sentiment separately.
- Detail page shows audit status before export buttons.
- Export buttons disabled when audit status is `fail`.

**Test Cases:**
- Selecting `earnings_update` shows period field.
- Generated report displays external evidence, local context separately, and sentiment.
- Audit `fail` disables DOCX/PPT export.
- Audit `warn` allows export and shows warning.

**Verification:**

```bash
cd frontend && npm test -- research-workflow-ui.test.js
```

**Commit:**

```bash
git add frontend/src/views/ResearchWorkbench.vue frontend/src/views/ResearchReportDetail.vue frontend/src/api.js frontend/src/__tests__/research-workflow-ui.test.js
git commit -m "feat(research): add workflow and evidence UI"
```

---

### Task 25: Add End-To-End Research API Tests

**Files:**
- Create: `tests/research/test_research_e2e.py`
- Modify: `tests/conftest.py` only if needed

**Behavior:**
- Exercise report creation, external evidence collection with fake providers, AI agent fake outputs, audit, Markdown generation, DOCX/PPT exports, and API reads in one backend flow.

**Test Cases:**
- Full company deep-dive happy path.
- Evidence provider failure path.
- AI agent malformed output path.
- Audit fail blocks export path.
- Multiple report types can coexist.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_research_e2e.py -q
```

**Commit:**

```bash
git add tests/research/test_research_e2e.py
git commit -m "test(research): add end-to-end research report coverage"
```

---

### Task 26: Add Research Test Plan Documentation

**Files:**
- Create: `docs/plans/2026-06-25-research-workbench-test-plan.md`
- Modify: `README.md`

**Behavior:**
- The test document must describe function boundaries, non-goals, test levels, and concrete test cases.
- README links to the implementation plan and test plan.

**Verification:**

```bash
test -f docs/plans/2026-06-25-research-workbench-test-plan.md
rg "Functional Boundary|Test Case Matrix|Out Of Scope" docs/plans/2026-06-25-research-workbench-test-plan.md
```

**Commit:**

```bash
git add docs/plans/2026-06-25-research-workbench-test-plan.md README.md
git commit -m "docs(research): add research workbench test plan"
```

---

### Task 27: Add Management Deep Dive Workflow

**Files:**
- Create: `src/step2quant/research/workflows_management.py`
- Create: `src/step2quant/research/templates/management_deep_dive.md.j2`
- Modify: `src/step2quant/research/workflows.py`
- Modify: `src/step2quant/research/agents.py`
- Test: `tests/research/test_management_deep_dive.py`

**Borrowed From:**
- `ai-berkshire/skills/management-deep-dive.md`
- `financial-services` source-citation discipline
- `ai-hedge-fund` persona-style management/capital allocation judgment

**Behavior:**
- Add report type `management_deep_dive`.
- Research founder/CEO/CFO/board background, incentives, ownership, capital allocation, major decisions, communication style, succession risk, governance risk.
- Required external evidence: official proxy/annual report/filing, management bio source, earnings call or shareholder letter, at least one independent news/profile source.
- Output a standalone management report and a reusable management section for company deep dives.

**Test Cases:**
- Missing manager name still works for company-level management report.
- Missing official governance evidence creates audit warning.
- Insider ownership and compensation claims require evidence IDs.
- Capital allocation score is not allowed without historical decision evidence.
- Succession risk section is always present.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_management_deep_dive.py -q
```

**Commit:**

```bash
git add src/step2quant/research/workflows_management.py src/step2quant/research/templates/management_deep_dive.md.j2 src/step2quant/research/workflows.py src/step2quant/research/agents.py tests/research/test_management_deep_dive.py
git commit -m "feat(research): add management deep dive workflow"
```

---

### Task 28: Add Private Company Research Workflow

**Files:**
- Create: `src/step2quant/research/workflows_private_company.py`
- Create: `src/step2quant/research/templates/private_company_research.md.j2`
- Modify: `src/step2quant/research/workflows.py`
- Test: `tests/research/test_private_company_research.py`

**Borrowed From:**
- `ai-berkshire/skills/private-company-research.md`
- `financial-services` private-equity diligence workflow

**Behavior:**
- Add report type `private_company_research`.
- Handle information scarcity explicitly: label facts, estimates, inferred ranges, and unknowns.
- Use first-principles questions: customer, willingness to pay, substitutes, retention, moat, distribution, unit economics if available.
- Use comparable public companies and transaction/news references for rough valuation ranges.

**Test Cases:**
- Private company report can be generated without ticker.
- Missing financials does not fail report; it produces `insufficient_data` or `watch` with low confidence.
- Inferred TAM/revenue/valuation must be marked as assumption.
- Comparable company evidence must include source URLs.
- Report includes an information-richness grade.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_private_company_research.py -q
```

**Commit:**

```bash
git add src/step2quant/research/workflows_private_company.py src/step2quant/research/templates/private_company_research.md.j2 src/step2quant/research/workflows.py tests/research/test_private_company_research.py
git commit -m "feat(research): add private company research workflow"
```

---

### Task 29: Add Quality Screen And Checklist Workflow

**Files:**
- Create: `src/step2quant/research/quality_screen.py`
- Create: `src/step2quant/research/templates/quality_screen.md.j2`
- Modify: `src/step2quant/research/workflows.py`
- Test: `tests/research/test_quality_screen.py`

**Borrowed From:**
- `ai-berkshire/skills/quality-screen.md`
- `ai-berkshire/skills/investment-checklist.md`

**Behavior:**
- Add report type `quality_screen`.
- Support one company or a list of companies.
- Implement hard filters: profitability, ROE/ROIC, debt, FCF, dilution, governance, cyclicality, valuation sanity.
- Implement Buffett-style checklist output with pass/fail/gray.
- Reject/gray results must include reason and missing data.

**Test Cases:**
- Company with missing FCF evidence gets gray, not pass.
- Red-flag governance evidence creates hard fail.
- Multi-company screen returns ranked table.
- Checklist rows require evidence or assumption labels.
- Output can feed candidates into company deep-dive workflow.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_quality_screen.py -q
```

**Commit:**

```bash
git add src/step2quant/research/quality_screen.py src/step2quant/research/templates/quality_screen.md.j2 src/step2quant/research/workflows.py tests/research/test_quality_screen.py
git commit -m "feat(research): add quality screen workflow"
```

---

### Task 30: Add Portfolio Review And Thesis Tracker Reports

**Files:**
- Create: `src/step2quant/research/portfolio_reports.py`
- Create: `src/step2quant/research/templates/portfolio_review.md.j2`
- Create: `src/step2quant/research/templates/thesis_tracker.md.j2`
- Modify: `src/step2quant/research/workflows.py`
- Test: `tests/research/test_portfolio_reports.py`

**Borrowed From:**
- `ai-berkshire/skills/portfolio-review.md`
- `ai-berkshire/skills/thesis-tracker.md`

**Behavior:**
- Add report types `portfolio_review` and `thesis_tracker`.
- This is report-only: no order generation, no trade execution, no backtest.
- Portfolio review covers concentration, country/sector/factor exposure, thesis health, correlated risks, cash buffer, and watchlist.
- Thesis tracker stores original thesis, key assumptions, kill criteria, evidence updates, and status: `intact`, `weakened`, `broken`, `needs_review`.

**Test Cases:**
- Portfolio review computes concentration from user-provided weights.
- Country/sector exposure uses user input and evidence metadata.
- Thesis tracker requires kill criteria.
- Broken thesis cannot produce `buy` recommendation without explicit override.
- Portfolio report does not create trades or position sizing instructions.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_portfolio_reports.py -q
```

**Commit:**

```bash
git add src/step2quant/research/portfolio_reports.py src/step2quant/research/templates/portfolio_review.md.j2 src/step2quant/research/templates/thesis_tracker.md.j2 src/step2quant/research/workflows.py tests/research/test_portfolio_reports.py
git commit -m "feat(research): add portfolio review and thesis tracker reports"
```

---

### Task 31: Add Excel Valuation Workbook Export

**Files:**
- Modify: `pyproject.toml`
- Create: `src/step2quant/research/xlsx_exporter.py`
- Modify: `src/step2quant/research/exporter.py`
- Modify: `src/step2quant/web/api.py`
- Test: `tests/research/test_xlsx_exporter.py`
- Test: `tests/web/test_research_xlsx_export_api.py`

**Borrowed From:**
- `financial-services` `xlsx-author`, `dcf-model`, `comps-analysis`
- `ai-berkshire` financial rigor tools

**Behavior:**
- Add export format `xlsx`.
- Generate workbook tabs:
  - `Summary`
  - `Evidence`
  - `Financial Metrics`
  - `Comps`
  - `Three Scenario`
  - `Reverse DCF`
  - `Audit`
- Workbook is an appendix to the report, not a live trading model.

**Test Cases:**
- XLSX file exists and has required sheets.
- Financial metric sheet contains source URL and retrieval date.
- Three-scenario sheet formulas or values match valuation engine.
- Missing valuation evidence blocks XLSX export or marks workbook warning.
- API returns downloadable XLSX file.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_xlsx_exporter.py tests/web/test_research_xlsx_export_api.py -q
```

**Commit:**

```bash
git add pyproject.toml src/step2quant/research/xlsx_exporter.py src/step2quant/research/exporter.py src/step2quant/web/api.py tests/research/test_xlsx_exporter.py tests/web/test_research_xlsx_export_api.py
git commit -m "feat(research): add valuation workbook export"
```

---

### Task 32: Add XLS Audit And Formula QA

**Files:**
- Create: `src/step2quant/research/xlsx_audit.py`
- Modify: `src/step2quant/research/audit.py`
- Test: `tests/research/test_xlsx_audit.py`

**Borrowed From:**
- `financial-services` `audit-xls`

**Behavior:**
- Audit generated XLSX workbooks for:
  - required sheets
  - broken formulas
  - unexpected blank required cells
  - hardcoded numbers in formula-only sections
  - missing source URL columns
  - valuation totals matching report structured data
- Audit findings are appended to `research_audits`.

**Test Cases:**
- Workbook missing `Evidence` sheet fails audit.
- Blank required metric source URL fails audit.
- Formula mismatch between XLSX and report valuation fails audit.
- Hardcoded value in a formula section warns.
- Clean workbook passes.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_xlsx_audit.py -q
```

**Commit:**

```bash
git add src/step2quant/research/xlsx_audit.py src/step2quant/research/audit.py tests/research/test_xlsx_audit.py
git commit -m "feat(research): add xlsx audit checks"
```

---

### Task 33: Add Data Connector Adapter Layer

**Files:**
- Create: `src/step2quant/research/connectors/__init__.py`
- Create: `src/step2quant/research/connectors/base.py`
- Create: `src/step2quant/research/connectors/registry.py`
- Create: `src/step2quant/research/connectors/http_json.py`
- Create: `src/step2quant/research/connectors/mcp_stub.py`
- Test: `tests/research/connectors/test_registry.py`
- Test: `tests/research/connectors/test_http_json.py`

**Borrowed From:**
- `financial-services` MCP connector architecture
- `ai-hedge-fund` Financial Datasets style data dependency

**Behavior:**
- Add connector abstraction independent of evidence providers.
- Support connector types:
  - `http_json`
  - `html_page`
  - `manual_url`
  - `mcp_stub`
  - future paid providers such as FactSet/CapIQ/Daloopa/Morningstar
- Connector credentials are config-driven and disabled by default.
- Tests use fake connectors only.

**Test Cases:**
- Registry can register and retrieve connector by name.
- Disabled connector is not used.
- Connector failure becomes provider warning, not report crash.
- MCP stub documents unsupported runtime and returns clear error.
- No secret values appear in logs or persisted evidence.

**Verification:**

```bash
.venv/bin/pytest tests/research/connectors/test_registry.py tests/research/connectors/test_http_json.py -q
```

**Commit:**

```bash
git add src/step2quant/research/connectors tests/research/connectors
git commit -m "feat(research): add data connector adapter layer"
```

---

### Task 34: Add Parallel Agent Orchestration

**Files:**
- Create: `src/step2quant/research/orchestrator.py`
- Modify: `src/step2quant/research/generator.py`
- Modify: `src/step2quant/core/models.py`
- Create: `migrations/versions/012_research_agent_runs.py`
- Test: `tests/research/test_orchestrator.py`

**Borrowed From:**
- `ai-berkshire` `investment-team` multi-agent flow
- `financial-services` managed-agent/subagent orchestration pattern

**Behavior:**
- Add `research_agent_runs` table to track agent status: `pending`, `running`, `completed`, `failed`, `skipped`.
- Orchestrator executes independent agents concurrently with bounded concurrency.
- Synthesis agent waits for required upstream agents.
- Audit agent runs last.
- Supports deterministic synchronous mode for tests.

**Test Cases:**
- Independent specialist/persona agents can run concurrently.
- Synthesis does not run before required agents complete.
- Failed optional persona agent does not fail whole report.
- Failed required evidence analyst fails or downgrades report according to workflow policy.
- Agent run status persists even when one agent raises.

**Verification:**

```bash
.venv/bin/pytest tests/research/test_orchestrator.py -q
```

**Commit:**

```bash
git add src/step2quant/research/orchestrator.py src/step2quant/research/generator.py src/step2quant/core/models.py migrations/versions/012_research_agent_runs.py tests/research/test_orchestrator.py
git commit -m "feat(research): add parallel agent orchestration"
```

---

## Execution Handoff

Plan complete and saved to `docs/plans/2026-06-25-research-workbench.md`.

Two execution options:

1. **Subagent-Driven (this session)** - dispatch fresh subagent per task, review between tasks, fast iteration.
2. **Parallel Session (separate)** - open a new session with `superpowers:executing-plans`, batch execution with checkpoints.

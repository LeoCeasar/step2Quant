# Research Workbench Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a research workbench to `step2Quant` that combines `ai-berkshire`'s Chinese value-investing report framework, `ai-hedge-fund`'s multi-investor persona analysis, and `financial-services`' institutional report discipline to generate auditable investment research reports.

**Architecture:** Build this as a new `research` domain inside `step2Quant`, not as a fork or direct import of the three external repos. The first version stores report briefs, agent outputs, external evidence, audits, final Markdown reports, and export artifacts in Postgres. Evidence collection must be external-research-first: official filings, investor relations materials, financial data pages/APIs, web/news search, and market sentiment sources are primary; existing `step2Quant` articles/signals/knowledge cards are optional context, not authoritative report evidence.

**Tech Stack:** Python 3.12+, SQLAlchemy 2, Alembic/Postgres JSONB, FastAPI, Pydantic, Click CLI, pytest, httpx, BeautifulSoup/lxml where needed, Vue 3 + Vite + Vitest, Markdown rendering via existing `frontend/src/markdown.js`, DOCX export via `python-docx`, PPT export via `python-pptx`.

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
        <p>生成可审计的中文投研报告：本地证据、多 Agent 分歧、最终 Markdown 报告。</p>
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
  })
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
.generate-button { padding: 10px 14px; border: 0; border-radius: 6px; background: #1f2937; color: white; cursor: pointer; }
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

The research workbench generates auditable Chinese investment research reports from local
step2Quant evidence. It combines:

- ai-berkshire-style Chinese value-investing report structure
- ai-hedge-fund-style investor persona viewpoints
- financial-services-style source citation and audit discipline

Run the API and frontend, then open `/research`.

```bash
uv run python -m step2quant.web
cd frontend && npm run dev
```

MVP output is Markdown. DOCX/PPT/Excel exports and external data-provider integrations are future phases.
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

## Follow-On Phases

### Phase 2: Real AI Agent Execution

Replace deterministic MVP output with an AI client protocol similar to `step2quant.signals.ai`. Each agent receives:

- report brief
- evidence candidates
- agent mandate
- required JSON schema

Each agent returns:

- `conclusion`
- `score`
- `confidence`
- `claims`
- `risks`
- `missing_data`
- `content_md`

### Phase 3: Financial Model Layer

Add valuation modules inspired by `financial-services`:

- comparable companies table
- reverse DCF assumptions
- three-scenario valuation
- financial metric evidence rows with source/date/unit

No valuation number should appear in a final report unless stored in `research_evidence` with source metadata.

### Phase 4: Report Types

Add:

- earnings update
- industry funnel
- investment committee memo
- quick price-move report

### Phase 5: Export And Publishing

Add:

- Markdown download
- DOCX export
- PPT outline export
- report versioning
- audit gate before publish/export

---

## Execution Handoff

Plan complete and saved to `docs/plans/2026-06-25-research-workbench.md`.

Two execution options:

1. **Subagent-Driven (this session)** - dispatch fresh subagent per task, review between tasks, fast iteration.
2. **Parallel Session (separate)** - open a new session with `superpowers:executing-plans`, batch execution with checkpoints.

# Research Workbench Test Plan

**Feature:** step2Quant Research Workbench  
**Primary Plan:** `docs/plans/2026-06-25-research-workbench.md`  
**Goal:** Verify that the research workbench generates auditable Chinese investment research reports from fresh external evidence, structured multi-agent analysis, market sentiment, and exportable Markdown/DOCX/PPT artifacts.

---

## Functional Boundary

### In Scope

| Boundary | Covered Behavior |
|---|---|
| Report lifecycle | Create, list, read, generate, fail safely, regenerate, export. |
| Report types | Company deep dive, earnings update, industry funnel, IC memo, quick price-move report. |
| Specialist reports | Management deep dive, private company research, quality screen/checklist, portfolio review, thesis tracker. |
| External evidence | Filings, IR pages, public financial metrics, web/news search, sentiment sources. |
| Data connectors | Configurable connector layer for HTTP/manual/MCP-stub/future paid providers without requiring paid provider access in tests. |
| Local context | Existing articles, signal clusters, events, and knowledge cards may be attached as `local_context`, but cannot satisfy required authoritative evidence checks. |
| Evidence ledger | Stores source type, title, URL, claim, published/filing date, retrieval timestamp, metric fields, confidence, and optional local object IDs. |
| Agent outputs | Each agent returns structured JSON and Markdown; invalid output is recoverable and audited. |
| Market sentiment | Independent sentiment analysis with data window, expiration, drivers, contradictions, and separate report section. |
| Valuation | Three-scenario valuation, reverse DCF, comps table, and metric-source validation. |
| Excel appendix | XLSX valuation workbook export and workbook audit. |
| Agent orchestration | Required/optional agents, bounded parallel execution, status tracking, synthesis dependencies. |
| Audit gate | Evidence coverage, citation quality, metric validation, sentiment freshness, claim citation, recommendation consistency, export blocking on hard failures. |
| Exports | Markdown, DOCX, and PPT artifacts can be generated and downloaded. |
| UI | Workbench list/create, report detail, agent outputs, evidence ledger, sentiment section, audit status, export buttons. |

### Out Of Scope

| Boundary | Reason |
|---|---|
| Trading execution | Product is for research report generation. |
| Backtesting | Explicitly excluded from this feature. |
| Portfolio order sizing | Belongs to trading/portfolio modules. |
| Automatic publication/distribution | Exports are drafts for user review. |
| Paid data provider availability in tests | Provider interfaces are tested with fake clients; paid sources can be integration-tested separately. |
| Treating local step2Quant feed as authoritative evidence | Local records are context only. |
| Live paid-provider integration in CI | CI uses fake connectors; real provider smoke tests are manual/integration-only. |

---

## Test Levels

| Level | Scope | Command |
|---|---|---|
| Model tests | SQLAlchemy models, relationships, constraints, migrations assumptions | `.venv/bin/pytest tests/test_models_research.py -q` |
| Unit tests | Evidence providers, sentiment, valuation, templates, audit, export service | `.venv/bin/pytest tests/research -q` |
| API tests | FastAPI create/generate/export/report-type endpoints | `.venv/bin/pytest tests/web/test_research_*.py -q` |
| Frontend tests | Vue workbench/detail/export UI behavior | `cd frontend && npm test -- research` |
| E2E backend flow | Fake providers + fake AI + audit + export in one report run | `.venv/bin/pytest tests/research/test_research_e2e.py -q` |
| Connector tests | Provider/connector registry, fake HTTP JSON, MCP stub behavior | `.venv/bin/pytest tests/research/connectors -q` |
| Lint/static checks | Python style and obvious errors | `.venv/bin/ruff check src/step2quant/research src/step2quant/web tests/research tests/web` |

---

## Test Case Matrix

### Report Lifecycle

| ID | Scenario | Expected |
|---|---|---|
| RPT-001 | Create company deep-dive report with subject/ticker/market | `research_reports` row in `draft`; title defaults to `{subject} 投资研究报告`. |
| RPT-002 | List reports | Newest updated report appears first. |
| RPT-003 | Get report detail | Includes agent outputs, evidence items, audits, exports. |
| RPT-004 | Generate report successfully | Status becomes `ready`; `body_md` contains required sections. |
| RPT-005 | Generate report with provider timeout | Status still becomes `ready` or `failed` according to severity; audit records provider failure. |
| RPT-006 | Regenerate report | Replaces prior agent/evidence/audit artifacts safely without duplicate rows. |

### Evidence Providers

| ID | Scenario | Expected |
|---|---|---|
| EVD-001 | Filing provider returns annual report URL | Evidence source type is `official_filing`; URL, title, date, retrieved_at stored. |
| EVD-002 | IR provider returns earnings release | Evidence source type is `investor_relations`. |
| EVD-003 | Financial metrics provider returns revenue/net income/market cap | Metric fields are populated with unit and source URL. |
| EVD-004 | Two financial sources disagree materially | Audit emits metric variance warning/failure. |
| EVD-005 | News search provider returns current article | Evidence source type is `news_search`, not `local_context`. |
| EVD-006 | Local article is attached | Evidence source type is `local_context`; cannot satisfy official evidence requirement. |
| EVD-007 | Duplicate URL appears from two providers | One evidence row or deterministic dedupe result. |
| EVD-008 | Provider returns empty results | Report continues with missing-evidence audit warning. |

### Agent Execution

| ID | Scenario | Expected |
|---|---|---|
| AGT-001 | Specialist agent returns valid JSON | Persisted to `research_agent_outputs` with structured payload and Markdown. |
| AGT-002 | Persona agent returns conclusion and score | Appears in multi-agent disagreement table. |
| AGT-003 | Agent cites nonexistent evidence ID | Audit warning/failure; claim not treated as supported. |
| AGT-004 | Agent returns malformed JSON | Agent output records failure; report generation continues where possible. |
| AGT-005 | Synthesis agent reads prior outputs | Final Markdown includes evidence, sentiment, valuation, risk, and disagreement sections. |

### Market Sentiment

| ID | Scenario | Expected |
|---|---|---|
| SEN-001 | Positive recent headlines dominate | Sentiment label is positive with drivers listed. |
| SEN-002 | Positive and negative headlines conflict | Sentiment contradictions are recorded. |
| SEN-003 | Sentiment evidence is stale | Sentiment expires and audit warns. |
| SEN-004 | Sentiment positive but fundamentals incomplete | Recommendation is not upgraded solely due to sentiment. |
| SEN-005 | Sentiment section renders in Markdown and UI | Report shows window, label, score, drivers, contradictions. |

### Valuation

| ID | Scenario | Expected |
|---|---|---|
| VAL-001 | EPS, growth, PE, years provided | Three-scenario valuation computes target EPS and target price. |
| VAL-002 | EPS missing | Valuation blocked; missing-data audit warning. |
| VAL-003 | Reverse DCF assumptions generated | Structured assumptions stored and rendered. |
| VAL-004 | Comps row lacks source URL | Comps row rejected or audit fails. |
| VAL-005 | Market cap verification price × shares differs from reported | Audit emits variance warning/failure. |

### Report Templates

| ID | Scenario | Expected |
|---|---|---|
| TPL-001 | Company deep dive | Required sections: conclusion, evidence, business, moat, financials, valuation, sentiment, risk, agents, audit. |
| TPL-002 | Earnings update | Required sections: beat/miss, guidance, estimate changes, thesis impact, sentiment, audit. |
| TPL-003 | Industry funnel | Required sections: market map, universe, screen table, top picks, rejects. |
| TPL-004 | IC memo | Required sections: decision request, bull/bear, valuation, assumptions, kill criteria. |
| TPL-005 | Price-move report | Required sections: what happened, evidence, sentiment, fundamental impact, action framework. |

### Specialist Workflows

| ID | Scenario | Expected |
|---|---|---|
| SPC-001 | Management deep dive without named manager | Company-level management report is generated. |
| SPC-002 | Management report missing official governance source | Audit status at least `warn`. |
| SPC-003 | Management compensation/ownership claim lacks source | Audit flags uncited governance claim. |
| SPC-004 | Private company report without ticker | Report generates with information-richness grade. |
| SPC-005 | Private company inferred valuation | Valuation is marked as assumption and cites comparable evidence. |
| SPC-006 | Quality screen with missing FCF data | Result is gray, not pass. |
| SPC-007 | Quality screen red-flag governance evidence | Hard fail with reason. |
| SPC-008 | Multi-company quality screen | Outputs ranked table with pass/fail/gray. |

### Portfolio And Thesis Reports

| ID | Scenario | Expected |
|---|---|---|
| PTF-001 | Portfolio review with weights | Concentration and exposure tables are generated. |
| PTF-002 | Portfolio review output | Does not include trade/order instructions. |
| PTF-003 | Thesis tracker without kill criteria | Validation fails or audit warns. |
| PTF-004 | Broken thesis status | Report cannot recommend buy without explicit override. |
| PTF-005 | Thesis evidence update | Original thesis, new evidence, status, and next review date are rendered. |

### Audit Gate

| ID | Scenario | Expected |
|---|---|---|
| AUD-001 | No official evidence | Audit status `warn`. |
| AUD-002 | Fabricated metric or uncited number | Audit status `fail`. |
| AUD-003 | Agent claim without evidence and not marked assumption | Audit status `warn` or `fail` by severity. |
| AUD-004 | Sentiment expired | Audit status `warn`. |
| AUD-005 | Recommendation `buy` with high missing-data severity | Audit status `fail` or recommendation downgraded. |
| AUD-006 | Audit fail before export | DOCX/PPT export blocked. |

### Exports

| ID | Scenario | Expected |
|---|---|---|
| EXP-001 | Export Markdown | `.md` file exists; `research_exports` row created. |
| EXP-002 | Export DOCX | `.docx` file exists and includes title, report body, audit warning. |
| EXP-003 | Export PPT | `.pptx` file exists and includes title, conclusion, evidence, sentiment, risk slides. |
| EXP-004 | Re-export same format | Existing export record updated, not duplicated. |
| EXP-005 | Unsupported format | API returns clear 400 error. |
| EXP-006 | Export with audit fail | API returns blocking error. |
| EXP-007 | Export XLSX valuation appendix | Workbook exists with required sheets. |
| EXP-008 | Re-export XLSX | Existing export row updated, not duplicated. |

### XLSX Audit

| ID | Scenario | Expected |
|---|---|---|
| XLS-001 | Workbook missing required sheet | Audit fails. |
| XLS-002 | Required metric source URL blank | Audit fails. |
| XLS-003 | Valuation total mismatches report structured data | Audit fails. |
| XLS-004 | Formula-only section contains hardcoded value | Audit warns. |
| XLS-005 | Clean workbook | Audit passes. |

### Data Connectors

| ID | Scenario | Expected |
|---|---|---|
| CON-001 | Register connector by name | Registry returns connector spec. |
| CON-002 | Disabled connector selected | Connector is skipped. |
| CON-003 | HTTP JSON connector succeeds | Normalized provider payload returned. |
| CON-004 | Connector timeout | Provider warning recorded, report does not crash. |
| CON-005 | MCP stub invoked | Clear unsupported-runtime error. |
| CON-006 | Connector uses secret config | Secrets are not logged or persisted. |

### Parallel Agent Orchestration

| ID | Scenario | Expected |
|---|---|---|
| ORC-001 | Independent agents scheduled | Specialist/persona agents run with bounded concurrency. |
| ORC-002 | Synthesis dependency | Synthesis waits for required upstream agents. |
| ORC-003 | Optional persona fails | Report continues with audit warning. |
| ORC-004 | Required evidence analyst fails | Report fails or downgrades per workflow policy. |
| ORC-005 | Agent raises exception | `research_agent_runs` status persists as failed. |

### API

| ID | Scenario | Expected |
|---|---|---|
| API-001 | `POST /api/research/reports` | 201 with report detail. |
| API-002 | `GET /api/research/reports` | 200 list of summaries. |
| API-003 | `GET /api/research/reports/{id}` | 200 detail or 404 missing. |
| API-004 | `POST /api/research/reports/{id}/generate` | 200 generated detail or 404 missing. |
| API-005 | `POST /api/research/reports/{id}/exports/{format}` | 200 detail with export metadata or 400/404. |
| API-006 | `GET /api/research/reports/{id}/exports/{format}` | FileResponse for existing artifact or 404. |

### Frontend

| ID | Scenario | Expected |
|---|---|---|
| UI-001 | Workbench route opens | Lists reports and shows create form. |
| UI-002 | Selecting report type changes required fields | Earnings update asks for period; industry funnel asks for theme. |
| UI-003 | Generate button clicked | Calls API and renders Markdown. |
| UI-004 | Evidence table rendered | Shows external evidence and local context separately. |
| UI-005 | Sentiment rendered | Shows label, score, window, drivers, contradictions. |
| UI-006 | Audit fail | Export buttons disabled. |
| UI-007 | Export DOCX/PPT | Calls export endpoint and downloads file URL. |

---

## Acceptance Criteria

- Report generation can run with fake external providers and fake AI client in tests.
- No report-grade claim depends only on local `step2Quant` feed data.
- Missing evidence produces visible audit warnings instead of invented data.
- Market sentiment is shown separately from fundamental conclusion.
- Markdown is canonical and renders in the UI.
- DOCX/PPT exports are available from the report detail page.
- XLSX valuation appendix export and audit are available when valuation evidence exists.
- Management, private company, quality screen, portfolio review, and thesis tracker report workflows are covered.
- Connector adapters are pluggable and can be tested without paid data-provider access.
- Parallel agent orchestration records agent run state and respects synthesis/audit dependencies.
- Failed providers or malformed agent outputs do not corrupt existing report records.
- Audit failures can block export.
- All test commands listed in this document pass before the feature is considered complete.

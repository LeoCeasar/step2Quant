# Research Workbench — Phase 1: Wire Built Modules Into Live Generation

**Date:** 2026-06-25
**Status:** Approved design, ready for implementation plan
**Primary plan:** `docs/plans/2026-06-25-research-workbench.md`
**Test plan:** `docs/plans/2026-06-25-research-workbench-test-plan.md`

## Problem

The research workbench has many advanced capabilities coded as standalone modules
(`sentiment.py`, `valuation.py`, `orchestrator.py`, `workflows_management.py`,
`workflows_private_company.py`, `portfolio_reports.py`, `quality_screen.py`), each with
passing unit tests. But the **live generation entry point**
(`research/generator.py::generate_report`, called by `POST /api/research/reports/{id}/generate`)
never invokes them. It runs a thin MVP path: collect evidence → run agents in a plain
sequential loop → render a template with static prose.

Consequences observed in code review:

- `report.structured` is only ever set to `{"user_notes", "evidence_count"}`, so the
  `sentiment` and `valuation` keys are never populated.
- `audit.py` checks that read `report.structured.get("sentiment")` /
  `.get("valuation")` (sentiment expiry, `valuation_blocked_buy`) can never fire in
  production.
- `run_agent_orchestration` is never called, so `research_agent_runs` (migration 012) is
  never written during real generation.
- All five specialist workflows are orphaned — every report type runs the same generic
  agent loop.
- `_recommendation_from_evidence` is a stub whose two non-empty branches return an
  identical `("watch", "medium")`, so `buy` is never produced and the buy-gate audits are
  dead.

**Goal of Phase 1:** wire every built module into the live `generate_report` path so the
capabilities the design promises actually run on the real API path and become testable
end-to-end with fake providers and a fake AI client.

### Roadmap context (decided priority order)

This is the first of four sub-projects, each with its own spec → plan → implementation:

1. **Phase 1 (this spec):** wire built modules into live generation.
2. **Phase 2:** replace fake providers + `FakeAIClient` with real data sources and a real
   Claude AI client.
3. **Phase 4:** fix the remaining correctness bugs (those not already folded into Phase 1).
4. **Phase 3:** new capabilities beyond the current design (report delete, async
   background generation, collaboration, new report types, notifications).

Phase 1 stays entirely on fake providers + `FakeAIClient`; no real external calls.

## Design decisions (settled during brainstorming)

- **Architecture:** one unified `generate_report` pipeline with **optional stages**, not
  a per-type dispatcher of separate pipeline classes. Stages are skipped (never
  reordered) based on what `workflows.py` already declares
  (`provider_capabilities`, `audit_checks`, presence of an agent key).
- **Sentiment/valuation data source:** **AI agents produce, deterministic modules
  validate/compute.** The `market_sentiment` and `financial_valuation` agents emit
  structured JSON; the deterministic `sentiment.py` / `valuation.py` functions parse,
  validate, and compute. Math and audits stay deterministic and testable; the AI supplies
  judgment. In Phase 1, `FakeAIClient` returns canned structured payloads.

## Section 1 — Pipeline backbone and stage gating

Refactor `generate_report` from a linear function into an ordered set of explicit,
independently testable stages, each `stage(ctx) -> None`.

```
generate_report(report_id, *, ai_client, evidence_providers, now=datetime.now(UTC)):
  report = load + status = "generating"
  ctx = PipelineContext(report, workflow, ai_client, providers, now, warnings=[])

  1. evidence_stage(ctx)        # collect_external_evidence, providers chosen by workflow.provider_capabilities
  2. agent_stage(ctx)           # run_agent_orchestration  (Section 2)
  3. sentiment_stage(ctx)       # if "sentiment" in provider_capabilities  (Section 3)
  4. valuation_stage(ctx)       # if "financial_valuation" in workflow.agent_keys  (Section 3)
  5. specialist_stage(ctx)      # dispatch by report_type  (Section 4)
  6. recommendation_stage(ctx)  # real recommendation engine  (Section 5)
  7. audit_stage(ctx)           # build_report_audits + workflow.audit_checks mapping  (Section 6)
  8. render_stage(ctx)          # template render with injected sections  (Section 6)
  report.status = "ready"  (or "failed" if a required agent failed)
```

Key points:

- `PipelineContext` is a lightweight dataclass carrying mutable cross-stage state
  (`report`, `s` (session), `evidence`, `report_context`, `evidence_context`,
  `valid_evidence_ids`, `upstream_outputs`, `failed_agents`, `specialist_recommendation`,
  `warnings`, `now`). It keeps stage signatures uniform and avoids long parameter lists.
- **Each stage catches its own exceptions**, degrades to an audit warning appended via
  `ctx.warnings`, and does not crash the whole report — matching the existing
  "provider failure → warning" and "malformed AI → failed agent" tolerance style. The only
  thing that sets `status = "failed"` is a required agent (`evidence_analyst`) failing,
  reusing the orchestrator's existing logic.
- `now` becomes an **explicit injected parameter** (default `datetime.now(UTC)`) so
  time-dependent audits (sentiment expiry, retrieved_at) can be driven deterministically
  in tests.
- Stage order is fixed; "optional" means **skip**, never reorder. `report.structured` is
  populated by stages **before** `audit_stage`, fixing the review bug where `structured`
  was assigned after audits ran (leaving sentiment/valuation audits permanently empty).

## Section 2 — Agent orchestration integration

Replace the sequential agent loop with `run_agent_orchestration`. Reconcile the two
persistence concepts — `ResearchAgentRun` (run-state: pending/running/completed/failed +
timestamps, migration 012, owned by the orchestrator) and `ResearchAgentOutput` (content:
conclusion/score/content_md/structured, owned by the generator) — with a **runner
closure**.

```python
def agent_stage(ctx):
    output_rows: dict[str, ResearchAgentOutput] = {}

    def runner(agent_key, upstream):                    # AgentRunner protocol
        spec = AGENT_REGISTRY[agent_key]
        result = run_structured_agent(                  # reused; includes claim-evidence validation
            agent=spec, client=ctx.ai_client,
            report_context=ctx.report_context,
            evidence_context=ctx.evidence_context,
            upstream_outputs=upstream,
            valid_evidence_ids=ctx.valid_evidence_ids,
        )
        output_rows[agent_key] = ResearchAgentOutput(
            agent_key=agent_key, role=spec.role, source_project=spec.source_project,
            conclusion=result.conclusion, score=result.score, confidence=result.confidence,
            content_md=result.content_md, structured=result.structured,
        )
        return AgentExecutionResult(agent_key, output=result.structured)

    ctx.upstream_outputs = run_agent_orchestration(
        ctx.s, ctx.report.id,
        agent_keys=list(ctx.workflow.agent_keys),
        runner=runner, synchronous=True,
    )
    ctx.report.agent_outputs.clear()
    ctx.report.agent_outputs.extend(
        output_rows[k] for k in ctx.workflow.agent_keys if k in output_rows
    )
    ctx.failed_agents = [r.agent_key for r in ctx.report.agent_runs if r.status == "failed"]
```

Points and existing issues to resolve:

- **Sequential execution (`synchronous=True`) in Phase 1.** Agents share one SQLAlchemy
  `Session`, which is not thread-safe, and the runner closure creates ORM rows. Bounded
  concurrency is deferred to Phase 2, where the runner will return pure data only and ORM
  writes happen back on the main thread. This constraint and TODO are recorded explicitly.
- `run_agent_orchestration` already routes `report_writer` (synthesis) and `report_auditor`
  (audit) to run last, after independent agents — so synthesis can read all upstream
  structured output via `upstream_outputs`. Unchanged.
- `upstream_outputs[agent_key] = result.output` (= structured) is what downstream agents
  receive. Unchanged.
- Required-agent failure: the orchestrator already sets `report.status = "failed"` when an
  agent in `REQUIRED_AGENT_KEYS` fails. The generator short-circuits remaining stages on
  failure but still renders a minimal report plus an audit note.

This writes `ResearchAgentRun` rows during real generation for the first time, making
ORC-001/005 testable on the live path (sequential variant).

## Section 3 — Sentiment and valuation stages

Both stages share the shape: **take the relevant agent's structured output → parse into the
deterministic module's input dataclass → call the existing pure function → write back to
`report.structured`.**

### Sentiment stage (`"sentiment" in workflow.provider_capabilities`)

```python
def sentiment_stage(ctx):
    raw = ctx.upstream_outputs.get("market_sentiment", {})
    evidence = [
        SentimentEvidence(source_type=e["source_type"], title=e["title"], tone=e["tone"],
                          score=float(e["score"]), observed_at=parse_iso(e["observed_at"]),
                          claim=e.get("claim", ""))
        for e in raw.get("sentiment_evidence", [])
    ]
    if not evidence:
        ctx.warnings.append("缺少市场情绪证据")
        return
    summary = analyze_sentiment(evidence, now=ctx.now)
    ctx.report.structured["sentiment"] = sentiment_summary_to_dict(summary)  # ISO strings
```

- `expires_at` is stored as an ISO string so `audit.py`'s
  `datetime.fromisoformat(expires_at)` works directly; the sentiment-expiry audit
  (SEN-003 / AUD-004) becomes reachable on the live path.
- Parse failures (missing field, bad score, bad date) are caught and degrade to a warning,
  never crash.

### Valuation stage (`"financial_valuation" in workflow.agent_keys`)

```python
def valuation_stage(ctx):
    raw = ctx.upstream_outputs.get("financial_valuation", {})
    eps = decimal_or_none(raw.get("eps"))
    assumptions = [
        ScenarioAssumption(name=a["name"], growth_rate=Decimal(str(a["growth_rate"])),
                           exit_pe=Decimal(str(a["exit_pe"])), years=int(a["years"]))
        for a in raw.get("scenarios", [])
    ]
    result = calculate_three_scenario_valuation(eps=eps, assumptions=assumptions)  # eps None -> "blocked"
    structured = {"status": result.status, "warnings": result.warnings,
                  "three_scenario": [scenario_to_dict(s) for s in result.scenarios]}
    if raw.get("reverse_dcf"):
        structured["reverse_dcf"] = build_reverse_dcf(**parse_dcf(raw["reverse_dcf"]))
    if raw.get("comps"):
        try:
            structured["comps"] = [comp_to_dict(c) for c in validate_comps(parse_comps(raw["comps"]))]
        except ValueError as exc:
            ctx.warnings.append(str(exc))  # comps missing source_url -> audit
    ctx.report.structured["valuation"] = structured
```

- `status = "blocked"` (EPS missing, VAL-002) is written to `structured`, so
  `audit.py`'s `valuation_blocked_buy` gate becomes reachable.
- With `report.structured["valuation"]` populated, the **XLSX export receives real
  valuation data for the first time** (XLS-001..005, EXP-007 testable on the live path).

### Supporting contracts

- `FakeAIClient` default output is extended: `market_sentiment` returns a
  `sentiment_evidence` list; `financial_valuation` returns `eps` / `scenarios` / `comps` —
  so the default happy path works without per-test hand-written responses.
- `report.structured` accumulates via `setdefault`/key assignment, never a wholesale
  overwrite, and now holds `sentiment` / `valuation` / `user_notes` / `evidence_count` /
  `specialist`. Confirm `models.py` does not use a shared mutable default for the JSON
  column (use a `default=dict` callable / per-row dict).

## Section 4 — Specialist post-processing (dispatch by type)

The five core types get no specialist processing; the five specialist types each get one
handler. **Policy-violation `ValueError`s are caught and recorded as audit fail/warn —
never crash the report.**

```python
SPECIALIST_HANDLERS = {
  "management_deep_dive":     handle_management,
  "private_company_research": handle_private_company,
  "quality_screen":           handle_quality_screen,
  "portfolio_review":         handle_portfolio_review,
  "thesis_tracker":           handle_thesis_tracker,
}

def specialist_stage(ctx):
    handler = SPECIALIST_HANDLERS.get(ctx.report.report_type)
    if handler is None:
        return
    try:
        handler(ctx)  # writes ctx.report.structured["specialist"] and/or audits
    except ValueError as exc:
        ctx.report.audits.append(ResearchAudit(
            status="fail", checks={"specialist_validation_failed": True}, notes=str(exc)))
```

Handler inputs come from **brief fields** (`holdings`, `original_thesis`, `kill_criteria`,
`companies` — already declared required by `workflows.py`) plus **agent structured output**
(claims, comparables, scores):

- **management:** evidence rows → `ManagementEvidence`; `management_quality` agent output →
  `ManagementClaim`; `report.audits += audit_management_claims(...)`;
  `structured["specialist"] = build_management_context(...)` (SPC-001/002/003).
- **private:** `build_private_company_context(...)` returns
  `recommendation` / `confidence` / `information_richness_grade`, stored in
  `ctx.specialist_recommendation` for Section 5 to apply; violations (inferred claim not
  marked assumption / comparable missing url) raise `ValueError` → audit fail
  (SPC-004/005).
- **quality_screen:** `brief["companies"]` (+ metrics/evidence from the financial agent) →
  `CompanyQualityInput[]` → `rank_quality_screen(...)` →
  `structured["specialist"]["screen"]` (pass/fail/gray, SPC-006/007/008).
- **portfolio:** `brief["holdings"]` → `PortfolioHolding[]` → `build_portfolio_review(...)`
  (already `report_only`, satisfying PTF-002 "no trade instructions").
- **thesis:** brief → `ThesisRecord` → `build_thesis_tracker(...)`; missing kill criteria /
  broken-thesis buy → `ValueError` → audit (PTF-003/004).

## Section 5 — Recommendation engine (replace stub)

```python
def recommendation_stage(ctx):
    base_rec, base_conf = derive_base_recommendation(ctx)        # real aggregation; can emit "buy"
    summary = ctx.report.structured.get("sentiment")
    rec = apply_sentiment_to_recommendation(base_rec, summary) if summary else base_rec
    rec = ctx.specialist_recommendation or rec                   # private/thesis override
    ctx.report.recommendation, ctx.report.confidence = rec, base_conf
```

`derive_base_recommendation` is deterministic and explainable (not a stub):

- No evidence → `("insufficient_data", "low")`.
- Otherwise take the `report_writer` synthesis conclusion if it emits a recommendation
  field; else aggregate persona/specialist conclusions, mapped to
  `{buy, watch, avoid, insufficient_data}`. Confidence is aggregated from agent
  confidences and the count of `missing_data` items.
- **It can produce `buy`**, which is what makes `audit.py`'s `valuation_blocked_buy`,
  `low_confidence_buy`, and AUD-005 buy-gates meaningful for the first time (previously
  `rec` was always `watch`, so the gates were dead).
- `apply_sentiment_to_recommendation` is currently a pass-through (sentiment never
  upgrades the rating), which satisfies SEN-004; the design records this "deliberately does
  not upgrade" intent explicitly.

## Section 6 — Audit mapping and template rendering

### Audit

`build_report_audits` stays the **universal baseline** (missing official evidence, uncited
metric, uncited agent claim, sentiment expired, `valuation_blocked_buy`,
`low_confidence_buy`), running last after `report.structured` is fully populated — so the
gates fire for real. Type-specific audits have two sources:

- Specialist handlers emit them directly (governance, kill_criteria, etc. — Section 4).
- A lightweight `AUDIT_CHECK_REGISTRY: dict[str, Callable[[ctx], list[ResearchAudit]]]`
  maps the `workflow.audit_checks` names that the **test matrix actually asserts**
  (e.g. `earnings_evidence`, `sentiment_freshness`, `universe_coverage`) to functions.
  Unimplemented, purely descriptive check names are safely skipped (no error), so we do not
  have to implement all ~30 names at once. Results are de-duplicated by their `checks`
  signature.

### Template rendering

A new `render_sections.py` turns `report.structured` dicts into Markdown fragments
(decoupled from the `.j2` templates and unit-testable):

- Templates gain new variables: `sentiment_section`, `valuation_section`, and per-type
  specialist variables (`screen_table`, `exposure_tables`, `thesis_section`, ...).
- The static prose in the "市场情绪" and "财务与估值" sections of `company_deep_dive`
  (and the other relevant templates) is replaced with rendered data; when a stage was
  skipped or empty, a "暂无…需补充" placeholder is rendered instead.
- Markdown stays the single canonical source (design requirement);
  `audit_required_sections` continues to validate that required sections are present.

## Section 7 — Testing strategy and folded-in bug fixes

All tests run with `FakeAIClient` + fake providers (CI-safe, no real external calls).

- Per-stage unit tests: `sentiment_stage`, `valuation_stage`, each of the five specialist
  handlers, the recommendation engine, the audit registry, `render_sections`.
- Extend `FakeAIClient` defaults (`market_sentiment` → `sentiment_evidence`,
  `financial_valuation` → `eps`/`scenarios`/`comps`) so the happy path needs no manual
  responses.
- E2E upgrade (`tests/research/test_research_e2e.py`): assert
  `report.structured["sentiment"]` and `["valuation"]` are populated, `ResearchAgentRun`
  rows exist, the buy-gate fires in a forced scenario, the XLSX contains real numbers, and
  all ten report types generate.
- Promote test-plan IDs **SEN / VAL / ORC / SPC / PTF / XLS / AUD** from isolated-module
  tests to coverage on the live `generate_report` path.
- `now` injection enables deterministic sentiment-expiry tests.
- Regenerate idempotency (RPT-006): each stage clears prior `structured` / `agent_runs` /
  `audits` / `evidence` rows; assert no duplicate rows after a second generate.
- Frontend (secondary within Phase 1): add the XLSX export button and render
  sentiment/valuation/specialist sections in `ResearchReportDetail.vue`; tests
  UI-005/006/007.

### Bugs fixed within Phase 1 (unavoidable on the wiring path)

1. `report.structured` assignment order (fixed by the staged design itself).
2. Export filename collision → include `report.id` in the export path (otherwise EXP tests
   with same-titled reports overwrite each other).
3. `ai.py` non-dict claim crash → add a type guard in `_validate_claim_evidence`
   (agent_stage robustness).
4. `quality_screen` empty-`fcf`-list false pass → treat empty evidence list as gray,
   not pass (SPC-006).

### Bugs deferred to Phase 2 (real data)

- `providers/_documents.py` date-parse crash on out-of-range month/day.
- `providers/financial_metrics.py` cross-unit grouping / signed-variance denominator.

These live in the provider layer, which Phase 1 exercises only with fake providers.

## Out of scope (Phase 1)

- Real external data providers and a real Claude AI client (Phase 2).
- Bounded-concurrency agent execution (Phase 2; Phase 1 is sequential).
- Report deletion, async/background generation, new report types, notifications (Phase 3).
- Provider-layer bug fixes listed above (Phase 4 / Phase 2).

## Acceptance criteria

- A real API generate of any of the ten report types populates
  `report.structured["sentiment"]` and/or `["valuation"]` where the workflow declares them.
- `ResearchAgentRun` rows are written for every agent during real generation.
- The recommendation engine can emit `buy`, and the `valuation_blocked_buy` /
  `low_confidence_buy` / AUD-005 audit gates fire on the live path when their conditions
  hold.
- Each specialist report type produces real structured specialist output (governance
  audits, pass/fail/gray screen, exposure tables, thesis status) on the live path.
- The XLSX export contains real three-scenario / reverse-DCF / comps data when valuation
  evidence exists.
- The four folded-in bugs are fixed and covered by tests.
- The test-plan SEN/VAL/ORC/SPC/PTF/XLS/AUD IDs pass against the live `generate_report`
  path, and the existing `tests/research`, `tests/web/test_research_*`, and
  `tests/test_models_research.py` suites stay green.

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from step2quant.core.models import ResearchAgentRun, ResearchReport
from step2quant.research.repository import get_report


@dataclass(frozen=True)
class AgentExecutionResult:
    agent_key: str
    output: dict


AgentRunner = Callable[[str, dict[str, dict]], AgentExecutionResult]


def runs_by_key(report: ResearchReport) -> dict[str, ResearchAgentRun]:
    return {run.agent_key: run for run in report.agent_runs}


REQUIRED_AGENT_KEYS = {"evidence_analyst"}
SYNTHESIS_AGENT_KEYS = {"report_writer"}
AUDIT_AGENT_KEYS = {"report_auditor"}


def run_agent_orchestration(
    s: Session,
    report_id: UUID,
    *,
    agent_keys: list[str],
    runner: AgentRunner,
    max_concurrency: int = 4,
    synchronous: bool = True,
    commit_each: bool = False,
) -> dict[str, dict]:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")

    # When commit_each is set (async background generation), commit after every
    # agent so ResearchAgentRun.status becomes visible to progress polling.
    after_each = s.commit if commit_each else None

    report.agent_runs.clear()
    s.flush()
    runs = {
        agent_key: ResearchAgentRun(
            report_id=report.id,
            agent_key=agent_key,
            status="pending",
            structured={},
        )
        for agent_key in agent_keys
    }
    report.agent_runs.extend(runs.values())
    s.flush()

    upstream_outputs: dict[str, dict] = {}
    independent = [
        key for key in agent_keys if key not in SYNTHESIS_AGENT_KEYS | AUDIT_AGENT_KEYS
    ]
    synthesis = [key for key in agent_keys if key in SYNTHESIS_AGENT_KEYS]
    audit = [key for key in agent_keys if key in AUDIT_AGENT_KEYS]

    _run_agent_batch(
        independent,
        runs,
        runner,
        upstream_outputs,
        max_concurrency=max_concurrency,
        synchronous=synchronous,
        after_each=after_each,
    )
    _run_agent_batch(synthesis, runs, runner, upstream_outputs, synchronous=True,
                     after_each=after_each)
    _run_agent_batch(audit, runs, runner, upstream_outputs, synchronous=True,
                     after_each=after_each)

    if any(runs[key].status == "failed" for key in REQUIRED_AGENT_KEYS if key in runs):
        report.status = "failed"
    s.flush()
    return upstream_outputs


def _run_agent_batch(
    agent_keys: list[str],
    runs: dict[str, ResearchAgentRun],
    runner: AgentRunner,
    upstream_outputs: dict[str, dict],
    *,
    max_concurrency: int = 4,
    synchronous: bool = True,
    after_each: Callable[[], None] | None = None,
) -> None:
    if synchronous or len(agent_keys) <= 1:
        for agent_key in agent_keys:
            _run_one(agent_key, runs[agent_key], runner, upstream_outputs)
            if after_each is not None:
                after_each()
        return

    with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
        futures = {
            executor.submit(runner, agent_key, dict(upstream_outputs)): agent_key
            for agent_key in agent_keys
        }
        for future in as_completed(futures):
            agent_key = futures[future]
            run = runs[agent_key]
            run.status = "running"
            run.started_at = datetime.now(UTC)
            try:
                result = future.result()
            except Exception as exc:
                run.status = "failed"
                run.error = str(exc)
                run.completed_at = datetime.now(UTC)
            else:
                run.status = "completed"
                run.structured = result.output
                run.completed_at = datetime.now(UTC)
                upstream_outputs[agent_key] = result.output
            if after_each is not None:
                after_each()


def _run_one(
    agent_key: str,
    run: ResearchAgentRun,
    runner: AgentRunner,
    upstream_outputs: dict[str, dict],
) -> None:
    run.status = "running"
    run.started_at = datetime.now(UTC)
    try:
        result = runner(agent_key, dict(upstream_outputs))
    except Exception as exc:
        run.status = "failed"
        run.error = str(exc)
        run.completed_at = datetime.now(UTC)
        return
    run.status = "completed"
    run.structured = result.output
    run.completed_at = datetime.now(UTC)
    upstream_outputs[agent_key] = result.output

from __future__ import annotations

from step2quant.research.agents import AGENT_REGISTRY

_DONE_STATUSES = {"completed", "failed"}


def compute_report_progress(report) -> dict:
    """Derive coarse generation progress from the report's agent runs.

    Reuses the already-persisted ResearchAgentRun.status (no extra schema), so a
    polling client can show "completed X / total" plus which agents are running.
    """
    runs = list(report.agent_runs)
    completed = sum(1 for run in runs if run.status in _DONE_STATUSES)
    running = [
        AGENT_REGISTRY[run.agent_key].display_name
        if run.agent_key in AGENT_REGISTRY
        else run.agent_key
        for run in runs
        if run.status == "running"
    ]
    return {
        "status": report.status,
        "completed": completed,
        "total": len(runs),
        "running": running,
    }

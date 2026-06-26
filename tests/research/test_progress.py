from types import SimpleNamespace

from step2quant.research.progress import compute_report_progress


def _run(agent_key, status):
    return SimpleNamespace(agent_key=agent_key, status=status)


def test_progress_counts_completed_and_failed_as_done():
    report = SimpleNamespace(
        status="generating",
        agent_runs=[
            _run("business_quality", "completed"),
            _run("risk_red_team", "failed"),
            _run("financial_valuation", "running"),
            _run("market_sentiment", "pending"),
        ],
    )

    progress = compute_report_progress(report)

    assert progress["status"] == "generating"
    assert progress["total"] == 4
    assert progress["completed"] == 2
    assert progress["running"] == ["财务估值分析师"]


def test_progress_empty_runs():
    report = SimpleNamespace(status="generating", agent_runs=[])
    progress = compute_report_progress(report)
    assert progress == {"status": "generating", "completed": 0, "total": 0, "running": []}


def test_progress_unknown_agent_key_falls_back_to_key():
    report = SimpleNamespace(
        status="generating",
        agent_runs=[_run("mystery_agent", "running")],
    )
    progress = compute_report_progress(report)
    assert progress["running"] == ["mystery_agent"]

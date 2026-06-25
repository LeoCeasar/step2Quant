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

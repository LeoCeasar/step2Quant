import threading
import time

from step2quant.core.models import ResearchAgentRun
from step2quant.research import repository
from step2quant.research.orchestrator import AgentExecutionResult, run_agent_orchestration


def _report(session):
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
    return report


class RecordingRunner:
    def __init__(self, failures=None):
        self.failures = failures or set()
        self.calls = []
        self.active = 0
        self.max_active = 0
        self.lock = threading.Lock()

    def __call__(self, agent_key, upstream_outputs):
        with self.lock:
            self.calls.append((agent_key, tuple(upstream_outputs)))
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.02)
        with self.lock:
            self.active -= 1
        if agent_key in self.failures:
            raise RuntimeError(f"{agent_key} failed")
        return AgentExecutionResult(agent_key=agent_key, output={"agent_key": agent_key})


def test_commit_each_commits_after_every_agent(session):
    report = _report(session)
    runner = RecordingRunner()
    counter = {"n": 0}
    original_commit = session.commit

    def counting_commit():
        counter["n"] += 1
        return original_commit()

    session.commit = counting_commit
    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "risk_red_team", "report_writer", "report_auditor"],
        runner=runner,
        synchronous=True,
        commit_each=True,
    )
    assert counter["n"] >= 4


def test_commit_each_default_does_not_commit(session):
    report = _report(session)
    runner = RecordingRunner()
    counter = {"n": 0}
    original_commit = session.commit

    def counting_commit():
        counter["n"] += 1
        return original_commit()

    session.commit = counting_commit
    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "report_writer", "report_auditor"],
        runner=runner,
        synchronous=True,
    )
    assert counter["n"] == 0


def test_independent_agents_can_run_concurrently(session):
    report = _report(session)
    runner = RecordingRunner()

    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "risk_red_team", "buffett_persona"],
        runner=runner,
        max_concurrency=3,
        synchronous=False,
    )

    assert runner.max_active > 1


def test_synthesis_waits_for_required_agents_and_audit_runs_last(session):
    report = _report(session)
    runner = RecordingRunner()

    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "risk_red_team", "report_writer", "report_auditor"],
        runner=runner,
        synchronous=True,
    )

    calls = [agent_key for agent_key, _ in runner.calls]
    assert calls[-2:] == ["report_writer", "report_auditor"]
    writer_call = next(item for item in runner.calls if item[0] == "report_writer")
    assert set(writer_call[1]) == {"business_quality", "risk_red_team"}


def test_failed_optional_persona_does_not_fail_whole_report(session):
    report = _report(session)
    runner = RecordingRunner(failures={"buffett_persona"})

    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "buffett_persona", "report_writer", "report_auditor"],
        runner=runner,
        synchronous=True,
    )

    session.refresh(report)
    assert report.status == "draft"
    persona_run = (
        session.query(ResearchAgentRun)
        .filter_by(report_id=report.id, agent_key="buffett_persona")
        .one()
    )
    assert persona_run.status == "failed"


def test_failed_required_evidence_analyst_marks_report_failed(session):
    report = _report(session)
    runner = RecordingRunner(failures={"evidence_analyst"})

    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["evidence_analyst", "business_quality", "report_writer"],
        runner=runner,
        synchronous=True,
    )

    session.refresh(report)
    assert report.status == "failed"


def test_agent_run_status_persists_when_one_agent_raises(session):
    report = _report(session)
    runner = RecordingRunner(failures={"risk_red_team"})

    run_agent_orchestration(
        session,
        report.id,
        agent_keys=["business_quality", "risk_red_team"],
        runner=runner,
        synchronous=True,
    )

    statuses = {
        run.agent_key: run.status
        for run in session.query(ResearchAgentRun).filter_by(report_id=report.id)
    }
    assert statuses == {"business_quality": "completed", "risk_red_team": "failed"}

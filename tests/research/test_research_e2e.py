import pytest

from step2quant.core.models import ResearchAudit
from step2quant.research import repository
from step2quant.research.ai import FakeAIClient
from step2quant.research.exporter import export_report
from step2quant.research.generator import generate_report


class FailingEvidenceProvider:
    def search(self, *, subject_name, ticker, market):
        raise TimeoutError("provider timeout")


def test_full_company_deep_dive_api_happy_path(client):
    created = client.post(
        "/api/research/reports",
        json={"report_type": "company_deep_dive", "subject_name": "Tencent"},
    )
    assert created.status_code == 201
    report_id = created.json()["id"]

    generated = client.post(f"/api/research/reports/{report_id}/generate", json={})
    assert generated.status_code == 200
    # Async: the request returns immediately as "generating". The TestClient runs the
    # background task synchronously, so the report is finished by the next request.
    assert generated.json()["status"] == "generating"

    done = client.get(f"/api/research/reports/{report_id}").json()
    assert done["status"] == "ready"
    assert done["body_md"]

    exported = client.post(f"/api/research/reports/{report_id}/exports/docx")
    assert exported.status_code == 200
    assert any(item["format"] == "docx" for item in exported.json()["exports"])

    fetched = client.get(f"/api/research/reports/{report_id}")
    assert fetched.status_code == 200
    assert fetched.json()["agent_outputs"]


def test_evidence_provider_failure_becomes_audit_warning(session):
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

    generated = generate_report(
        session,
        report.id,
        evidence_providers=[FailingEvidenceProvider()],
    )

    assert generated.status == "ready"
    assert any("provider timeout" in (audit.notes or "") for audit in generated.audits)


def test_malformed_ai_output_path_is_recoverable(session):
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

    generated = generate_report(
        session,
        report.id,
        ai_client=FakeAIClient(responses={"business_quality": "{bad json"}),
    )

    assert generated.status == "ready"
    assert any(output.structured.get("status") == "failed" for output in generated.agent_outputs)


def test_audit_fail_blocks_export_path(session, tmp_path):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={},
    )
    report.status = "ready"
    report.body_md = "# Tencent"
    report.audits.append(
        ResearchAudit(status="fail", checks={"uncited_metric": True}, notes="Metric lacks source.")
    )
    session.commit()

    with pytest.raises(ValueError, match="audit fail"):
        export_report(session, report.id, "docx", output_dir=tmp_path)


def test_multiple_report_types_can_coexist(client):
    company = client.post(
        "/api/research/reports",
        json={"report_type": "company_deep_dive", "subject_name": "Tencent"},
    )
    earnings = client.post(
        "/api/research/reports",
        json={
            "report_type": "earnings_update",
            "subject_name": "Tencent",
            "brief": {"reporting_period": "2026Q1"},
        },
    )

    assert company.status_code == 201
    assert earnings.status_code == 201
    listed = client.get("/api/research/reports").json()
    assert {item["report_type"] for item in listed} >= {"company_deep_dive", "earnings_update"}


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
    created = client.post(
        "/api/research/reports",
        json={"report_type": report_type, "subject_name": "Subject", "brief": brief},
    )
    assert created.status_code == 201, created.text
    report_id = created.json()["id"]
    generated = client.post(f"/api/research/reports/{report_id}/generate", json={})
    assert generated.status_code == 200, generated.text
    assert generated.json()["status"] == "generating"
    body = client.get(f"/api/research/reports/{report_id}").json()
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

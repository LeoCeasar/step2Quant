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
    assert generated.json()["status"] == "ready"
    assert generated.json()["body_md"]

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

from datetime import UTC, datetime
from pathlib import Path

import pytest

from step2quant.core.models import ResearchAudit, ResearchEvidence
from step2quant.research import repository
from step2quant.research.audit import build_report_audits
from step2quant.research.exporter import export_report


def _ready_report(session):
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
    report.body_md = "# Tencent\n\n## 发布前审计\n\nBase report."
    session.flush()
    return report


def test_report_without_official_evidence_gets_warn(session):
    report = _ready_report(session)
    report.evidence_items.append(
        ResearchEvidence(
            source_type="news_search",
            title="News",
            claim="Recent catalyst.",
            url="https://example.com/news",
        )
    )

    audits = build_report_audits(report, now=datetime(2026, 6, 25, tzinfo=UTC))

    assert any(
        audit.status == "warn" and audit.checks["missing_official_evidence"]
        for audit in audits
    )


def test_uncited_financial_metric_gets_fail(session):
    report = _ready_report(session)
    report.evidence_items.append(
        ResearchEvidence(
            source_type="financial_data",
            title="Metric without source",
            claim="Revenue: 100",
            metric_name="revenue",
            metric_value="100",
            metric_unit="USD",
        )
    )

    audits = build_report_audits(report, now=datetime(2026, 6, 25, tzinfo=UTC))

    assert any(audit.status == "fail" and audit.checks["uncited_metric"] for audit in audits)


def test_positive_sentiment_cannot_override_failed_valuation_evidence(session):
    report = _ready_report(session)
    report.recommendation = "buy"
    report.structured = {
        "valuation": {"status": "blocked"},
        "sentiment": {
            "sentiment_label": "positive",
            "expires_at": (datetime(2026, 7, 1, tzinfo=UTC)).isoformat(),
        },
    }

    audits = build_report_audits(report, now=datetime(2026, 6, 25, tzinfo=UTC))

    assert any(audit.status == "fail" and audit.checks["valuation_blocked_buy"] for audit in audits)


def test_export_is_blocked_when_audit_is_fail(session, tmp_path):
    report = _ready_report(session)
    report.audits.append(
        ResearchAudit(status="fail", checks={"uncited_metric": True}, notes="Metric lacks source.")
    )
    session.commit()

    with pytest.raises(ValueError, match="audit fail"):
        export_report(session, report.id, "md", output_dir=tmp_path)


def test_export_is_allowed_with_warn_and_file_includes_warning_block(session, tmp_path):
    report = _ready_report(session)
    report.audits.append(
        ResearchAudit(
            status="warn",
            checks={"missing_official_evidence": True},
            notes="No official filing.",
        )
    )
    session.commit()

    exported = export_report(session, report.id, "md", output_dir=tmp_path)

    exported_text = Path(exported.file_path).read_text(encoding="utf-8")
    assert "## 审计警告" in exported_text
    assert "No official filing." in exported_text


def test_expired_sentiment_gets_warn(session):
    report = _ready_report(session)
    report.structured = {
        "sentiment": {
            "sentiment_label": "positive",
            "expires_at": (datetime(2026, 6, 20, tzinfo=UTC)).isoformat(),
        }
    }

    audits = build_report_audits(report, now=datetime(2026, 6, 25, tzinfo=UTC))

    assert any(audit.status == "warn" and audit.checks.get("sentiment_expired") for audit in audits)


from step2quant.research.audit import run_workflow_audit_checks  # noqa: E402


class _Report:
    def __init__(self, structured):
        self.structured = structured
        self.evidence_items = []
        self.recommendation = None
        self.confidence = None


def test_sentiment_freshness_check_warns_when_expired():
    report = _Report({"sentiment": {"expires_at": "2020-01-01T00:00:00+00:00"}})
    audits = run_workflow_audit_checks(report, ("sentiment_freshness",),
                                       now=datetime(2026, 1, 1, tzinfo=UTC))
    assert any(a.checks.get("sentiment_expired") for a in audits)


def test_unknown_check_names_are_skipped():
    report = _Report({})
    assert run_workflow_audit_checks(report, ("nonexistent_check",),
                                     now=datetime(2026, 1, 1, tzinfo=UTC)) == []

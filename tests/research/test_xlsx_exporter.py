from decimal import Decimal
from pathlib import Path

import openpyxl

from step2quant.core.models import ResearchEvidence
from step2quant.research import repository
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
    report.body_md = "# Tencent"
    report.structured = {
        "valuation": {
            "status": "ready",
            "three_scenario": [
                {"name": "base", "target_eps": "12.10", "target_price": "242.00"}
            ],
            "reverse_dcf": {"implied_growth_rate": "0.0800"},
            "comps": [{"name": "Peer", "metric_name": "pe", "metric_value": "20"}],
        }
    }
    report.evidence_items.append(
        ResearchEvidence(
            source_type="financial_data",
            title="Tencent financials",
            claim="Revenue: 100 CNY",
            url="https://example.com/financials",
            metric_name="revenue",
            metric_value="100",
            metric_unit="CNY",
        )
    )
    session.flush()
    return report


def test_xlsx_file_exists_and_has_required_sheets(session, tmp_path):
    report = _ready_report(session)
    session.commit()

    exported = export_report(session, report.id, "xlsx", output_dir=tmp_path)

    workbook = openpyxl.load_workbook(exported.file_path, data_only=False)
    assert {
        "Summary",
        "Evidence",
        "Financial Metrics",
        "Comps",
        "Three Scenario",
        "Reverse DCF",
        "Audit",
    }.issubset(workbook.sheetnames)


def test_financial_metric_sheet_contains_source_url_and_retrieval_date(session, tmp_path):
    report = _ready_report(session)
    session.commit()

    exported = export_report(session, report.id, "xlsx", output_dir=tmp_path)

    workbook = openpyxl.load_workbook(exported.file_path, data_only=False)
    sheet = workbook["Financial Metrics"]
    assert sheet["E2"].value == "https://example.com/financials"
    assert sheet["F2"].value is not None


def test_three_scenario_sheet_matches_report_structured_data(session, tmp_path):
    report = _ready_report(session)
    session.commit()

    exported = export_report(session, report.id, "xlsx", output_dir=tmp_path)

    workbook = openpyxl.load_workbook(exported.file_path, data_only=False)
    sheet = workbook["Three Scenario"]
    assert sheet["A2"].value == "base"
    assert Decimal(str(sheet["C2"].value)) == Decimal("242.00")


def test_missing_valuation_evidence_marks_workbook_warning(session, tmp_path):
    report = _ready_report(session)
    report.structured = {}
    session.commit()

    exported = export_report(session, report.id, "xlsx", output_dir=tmp_path)

    workbook = openpyxl.load_workbook(exported.file_path, data_only=False)
    assert workbook["Audit"]["A2"].value == "warn"
    assert "Missing valuation evidence" in workbook["Audit"]["B2"].value
    assert Path(exported.file_path).suffix == ".xlsx"

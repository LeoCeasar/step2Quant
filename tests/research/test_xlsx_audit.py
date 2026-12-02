from pathlib import Path

import openpyxl

from step2quant.research.xlsx_audit import audit_xlsx_workbook
from step2quant.research.xlsx_exporter import REQUIRED_WORKBOOK_SHEETS


def _workbook(path: Path):
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for name in REQUIRED_WORKBOOK_SHEETS:
        workbook.create_sheet(name)
    workbook["Financial Metrics"].append(["Metric", "Value", "Unit", "Title", "Source URL"])
    workbook["Financial Metrics"].append(["revenue", "100", "USD", "Source", "https://example.com"])
    workbook["Three Scenario"].append(["Scenario", "Target EPS", "Target Price"])
    workbook["Three Scenario"].append(["base", "12.10", "242.00"])
    workbook.save(path)


def test_workbook_missing_evidence_sheet_fails_audit(tmp_path):
    path = tmp_path / "missing.xlsx"
    _workbook(path)
    workbook = openpyxl.load_workbook(path)
    workbook.remove(workbook["Evidence"])
    workbook.save(path)

    findings = audit_xlsx_workbook(path, report_structured={})

    assert any(
        finding.status == "fail" and finding.check == "missing_sheet"
        for finding in findings
    )


def test_blank_required_metric_source_url_fails_audit(tmp_path):
    path = tmp_path / "blank-source.xlsx"
    _workbook(path)
    workbook = openpyxl.load_workbook(path)
    workbook["Financial Metrics"]["E2"] = ""
    workbook.save(path)

    findings = audit_xlsx_workbook(path, report_structured={})

    assert any(
        finding.status == "fail" and finding.check == "missing_metric_source_url"
        for finding in findings
    )


def test_formula_mismatch_between_xlsx_and_report_valuation_fails_audit(tmp_path):
    path = tmp_path / "mismatch.xlsx"
    _workbook(path)

    findings = audit_xlsx_workbook(
        path,
        report_structured={
            "valuation": {
                "three_scenario": [
                    {"name": "base", "target_price": "300.00"},
                ]
            }
        },
    )

    assert any(
        finding.status == "fail" and finding.check == "valuation_mismatch"
        for finding in findings
    )


def test_hardcoded_value_in_formula_section_warns(tmp_path):
    path = tmp_path / "hardcoded.xlsx"
    _workbook(path)
    workbook = openpyxl.load_workbook(path)
    workbook["Reverse DCF"].append(["Formula Only", "100"])
    workbook.save(path)

    findings = audit_xlsx_workbook(path, report_structured={})

    assert any(
        finding.status == "warn" and finding.check == "hardcoded_formula_section"
        for finding in findings
    )


def test_clean_workbook_passes(tmp_path):
    path = tmp_path / "clean.xlsx"
    _workbook(path)

    findings = audit_xlsx_workbook(
        path,
        report_structured={
            "valuation": {
                "three_scenario": [
                    {"name": "base", "target_price": "242.00"},
                ]
            }
        },
    )

    assert findings == []

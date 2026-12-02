from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import openpyxl

from step2quant.research.xlsx_exporter import REQUIRED_WORKBOOK_SHEETS


@dataclass(frozen=True)
class XlsxAuditFinding:
    status: str
    check: str
    notes: str


def audit_xlsx_workbook(path: Path, *, report_structured: dict) -> list[XlsxAuditFinding]:
    workbook = openpyxl.load_workbook(path, data_only=False)
    findings: list[XlsxAuditFinding] = []
    findings.extend(_audit_required_sheets(workbook))
    if findings:
        return findings

    findings.extend(_audit_metric_source_urls(workbook))
    findings.extend(_audit_valuation_totals(workbook, report_structured))
    findings.extend(_audit_formula_sections(workbook))
    return findings


def _audit_required_sheets(workbook) -> list[XlsxAuditFinding]:
    return [
        XlsxAuditFinding(
            status="fail",
            check="missing_sheet",
            notes=f"Workbook missing required sheet: {sheet_name}",
        )
        for sheet_name in REQUIRED_WORKBOOK_SHEETS
        if sheet_name not in workbook.sheetnames
    ]


def _audit_metric_source_urls(workbook) -> list[XlsxAuditFinding]:
    findings: list[XlsxAuditFinding] = []
    sheet = workbook["Financial Metrics"]
    for row in range(2, sheet.max_row + 1):
        metric_name = sheet.cell(row=row, column=1).value
        source_url = sheet.cell(row=row, column=5).value
        if metric_name and not source_url:
            findings.append(
                XlsxAuditFinding(
                    status="fail",
                    check="missing_metric_source_url",
                    notes=f"Metric row {row} has no source URL.",
                )
            )
    return findings


def _audit_valuation_totals(workbook, report_structured: dict) -> list[XlsxAuditFinding]:
    expected_by_name = {
        item.get("name"): str(item.get("target_price"))
        for item in report_structured.get("valuation", {}).get("three_scenario", [])
    }
    if not expected_by_name:
        return []

    findings: list[XlsxAuditFinding] = []
    sheet = workbook["Three Scenario"]
    for row in range(2, sheet.max_row + 1):
        name = sheet.cell(row=row, column=1).value
        target_price = str(sheet.cell(row=row, column=3).value)
        expected = expected_by_name.get(name)
        if expected is not None and target_price != expected:
            findings.append(
                XlsxAuditFinding(
                    status="fail",
                    check="valuation_mismatch",
                    notes=f"Scenario {name} target price {target_price} != report {expected}.",
                )
            )
    return findings


def _audit_formula_sections(workbook) -> list[XlsxAuditFinding]:
    findings: list[XlsxAuditFinding] = []
    sheet = workbook["Reverse DCF"]
    for row in range(1, sheet.max_row + 1):
        label = sheet.cell(row=row, column=1).value
        value = sheet.cell(row=row, column=2).value
        if label == "Formula Only" and value and not str(value).startswith("="):
            findings.append(
                XlsxAuditFinding(
                    status="warn",
                    check="hardcoded_formula_section",
                    notes=f"Reverse DCF row {row} contains hardcoded value.",
                )
            )
    return findings

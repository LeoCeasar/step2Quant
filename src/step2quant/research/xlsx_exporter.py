from __future__ import annotations

from pathlib import Path

import xlsxwriter

from step2quant.core.models import ResearchReport

REQUIRED_WORKBOOK_SHEETS = [
    "Summary",
    "Evidence",
    "Financial Metrics",
    "Comps",
    "Three Scenario",
    "Reverse DCF",
    "Audit",
]


def write_valuation_workbook(report: ResearchReport, path: Path) -> None:
    workbook = xlsxwriter.Workbook(path)
    try:
        summary = workbook.add_worksheet("Summary")
        evidence = workbook.add_worksheet("Evidence")
        metrics = workbook.add_worksheet("Financial Metrics")
        comps = workbook.add_worksheet("Comps")
        three_scenario = workbook.add_worksheet("Three Scenario")
        reverse_dcf = workbook.add_worksheet("Reverse DCF")
        audit = workbook.add_worksheet("Audit")

        _write_summary(summary, report)
        _write_evidence(evidence, report)
        _write_financial_metrics(metrics, report)
        _write_comps(comps, report)
        _write_three_scenario(three_scenario, report)
        _write_reverse_dcf(reverse_dcf, report)
        _write_audit(audit, report)
    finally:
        workbook.close()


def _write_summary(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Title", "Subject", "Ticker", "Market", "Recommendation", "Confidence"])
    sheet.write_row(
        1,
        0,
        [
            report.title,
            report.subject_name,
            report.ticker or "",
            report.market or "",
            report.recommendation or "",
            report.confidence or "",
        ],
    )


def _write_evidence(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Source Type", "Title", "Claim", "URL", "Published At", "Retrieved At"])
    for row, item in enumerate(report.evidence_items, start=1):
        sheet.write_row(
            row,
            0,
            [
                item.source_type,
                item.title,
                item.claim,
                item.url or "",
                item.published_at.isoformat() if item.published_at else "",
                item.retrieved_at.isoformat() if item.retrieved_at else "not_recorded",
            ],
        )


def _write_financial_metrics(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Metric", "Value", "Unit", "Title", "Source URL", "Retrieved At"])
    row = 1
    for item in report.evidence_items:
        if not item.metric_name:
            continue
        sheet.write_row(
            row,
            0,
            [
                item.metric_name,
                item.metric_value or "",
                item.metric_unit or "",
                item.title,
                item.url or "",
                item.retrieved_at.isoformat() if item.retrieved_at else "not_recorded",
            ],
        )
        row += 1


def _write_comps(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Name", "Metric", "Value", "Source URL"])
    for row, item in enumerate(report.structured.get("valuation", {}).get("comps", []), start=1):
        sheet.write_row(
            row,
            0,
            [
                item.get("name", ""),
                item.get("metric_name", ""),
                item.get("metric_value", ""),
                item.get("source_url", ""),
            ],
        )


def _write_three_scenario(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Scenario", "Target EPS", "Target Price"])
    scenarios = report.structured.get("valuation", {}).get("three_scenario", [])
    for row, scenario in enumerate(scenarios, start=1):
        sheet.write_row(
            row,
            0,
            [
                scenario.get("name", ""),
                scenario.get("target_eps", ""),
                scenario.get("target_price", ""),
            ],
        )


def _write_reverse_dcf(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Field", "Value"])
    reverse_dcf = report.structured.get("valuation", {}).get("reverse_dcf", {})
    for row, (key, value) in enumerate(reverse_dcf.items(), start=1):
        sheet.write_row(row, 0, [key, value])


def _write_audit(sheet, report: ResearchReport) -> None:
    sheet.write_row(0, 0, ["Status", "Notes"])
    row = 1
    valuation = report.structured.get("valuation", {})
    if not valuation:
        sheet.write_row(row, 0, ["warn", "Missing valuation evidence."])
        row += 1
    for audit in report.audits:
        sheet.write_row(row, 0, [audit.status, audit.notes or str(audit.checks)])
        row += 1

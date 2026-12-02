from __future__ import annotations

from pathlib import Path
from uuid import UUID

from docx import Document
from pptx import Presentation
from sqlalchemy.orm import Session

from step2quant.core.models import ResearchExport
from step2quant.research.export_templates import ppt_slide_headings
from step2quant.research.repository import get_report
from step2quant.research.xlsx_exporter import write_valuation_workbook


def _safe_name(value: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in value)
    return safe.strip("_") or "research_report"


def export_report(
    s: Session,
    report_id: UUID,
    format: str,
    *,
    output_dir: Path,
) -> ResearchExport:
    report = get_report(s, report_id)
    if report is None:
        raise ValueError(f"report not found: {report_id}")
    if not report.body_md:
        raise ValueError("report has no Markdown body")
    if format not in {"md", "docx", "pptx", "xlsx"}:
        raise ValueError(f"unsupported export format: {format}")
    slide_headings = ppt_slide_headings(report.report_type)
    if any(audit.status == "fail" for audit in report.audits):
        raise ValueError("report audit fail; export blocked")

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{_safe_name(report.title)}-{report.id}.{format}"
    markdown = _markdown_with_audit_warnings(report)

    if format == "md":
        path.write_text(markdown, encoding="utf-8")
    elif format == "docx":
        _write_docx(markdown, path)
    elif format == "pptx":
        _write_pptx(
            report.title,
            report.subject_name,
            report.ticker,
            report.market,
            slide_headings,
            path,
        )
    else:
        write_valuation_workbook(report, path)

    existing = next((item for item in report.exports if item.format == format), None)
    if existing is not None:
        existing.file_path = str(path)
        return existing
    export = ResearchExport(format=format, file_path=str(path))
    report.exports.append(export)
    return export


def _markdown_with_audit_warnings(report) -> str:
    warnings = [audit for audit in report.audits if audit.status == "warn"]
    if not warnings:
        return report.body_md
    warning_lines = "\n".join(f"- {audit.notes or audit.checks}" for audit in warnings)
    return f"{report.body_md}\n\n## 审计警告\n\n{warning_lines}\n"


def _write_docx(markdown: str, path: Path) -> None:
    doc = Document()
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("# "):
            doc.add_heading(stripped[2:].strip(), level=1)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=2)
        elif not stripped.startswith("|"):
            doc.add_paragraph(stripped)
    doc.save(path)


def _write_pptx(
    title: str,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    slide_headings: list[str],
    path: Path,
) -> None:
    deck = Presentation()
    title_slide = deck.slides.add_slide(deck.slide_layouts[0])
    title_slide.shapes.title.text = title
    title_slide.placeholders[1].text = f"{subject_name} · {ticker or '-'} · {market or '-'}"
    for heading in slide_headings:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = heading
        slide.placeholders[1].text = "详见 Markdown 正文。"
    deck.save(path)

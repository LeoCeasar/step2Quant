from pathlib import Path

import pytest
from docx import Document
from pptx import Presentation

from step2quant.core.models import ResearchAudit
from step2quant.research import repository
from step2quant.research.exporter import export_report


def _report(session, report_type="company_deep_dive"):
    report = repository.create_report(
        session,
        report_type=report_type,
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={},
    )
    report.status = "ready"
    report.body_md = "# Tencent 投资研究报告\n\n## 一句话结论\n\n观察。\n"
    session.flush()
    return report


def test_docx_contains_report_title_and_audit_warning(session, tmp_path):
    report = _report(session)
    report.audits.append(
        ResearchAudit(
            status="warn",
            checks={"missing_official_evidence": True},
            notes="No official filing.",
        )
    )
    session.commit()

    exported = export_report(session, report.id, "docx", output_dir=tmp_path)

    document_text = "\n".join(p.text for p in Document(exported.file_path).paragraphs)
    assert "Tencent 投资研究报告" in document_text
    assert "审计警告" in document_text
    assert "No official filing." in document_text


def test_ppt_contains_required_deep_dive_slides(session, tmp_path):
    report = _report(session)
    session.commit()

    exported = export_report(session, report.id, "pptx", output_dir=tmp_path)

    deck = Presentation(exported.file_path)
    slide_titles = [slide.shapes.title.text for slide in deck.slides if slide.shapes.title]
    for title in ["Tencent 投资研究报告", "一句话结论", "证据台账", "市场情绪", "风险与否决项"]:
        assert title in slide_titles


def test_unsupported_report_type_export_raises_clear_error(session, tmp_path):
    report = _report(session, report_type="unsupported_type")
    session.commit()

    with pytest.raises(ValueError, match="unsupported export report type"):
        export_report(session, report.id, "pptx", output_dir=tmp_path)


def test_reexport_replaces_prior_artifact_for_same_format(session, tmp_path):
    report = _report(session)
    session.commit()

    first = export_report(session, report.id, "md", output_dir=tmp_path)
    report.body_md = "# Updated Tencent Report"
    second = export_report(session, report.id, "md", output_dir=tmp_path)
    session.commit()

    assert first.id == second.id
    assert len(report.exports) == 1
    assert Path(second.file_path).read_text(encoding="utf-8").startswith("# Updated")

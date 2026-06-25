from pathlib import Path

from step2quant.research import repository
from step2quant.research.exporter import export_report
from step2quant.research.generator import generate_report


def test_export_report_writes_md_docx_and_pptx(session, tmp_path):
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
    report = generate_report(session, report.id)
    session.commit()

    md = export_report(session, report.id, "md", output_dir=tmp_path)
    docx = export_report(session, report.id, "docx", output_dir=tmp_path)
    pptx = export_report(session, report.id, "pptx", output_dir=tmp_path)
    session.commit()

    assert Path(md.file_path).suffix == ".md"
    assert Path(docx.file_path).suffix == ".docx"
    assert Path(pptx.file_path).suffix == ".pptx"
    assert Path(md.file_path).exists()
    assert Path(docx.file_path).exists()
    assert Path(pptx.file_path).exists()


def test_same_title_reports_do_not_collide(session, tmp_path):
    a = repository.create_report(session, report_type="company_deep_dive", subject_name="Tencent",
                                 ticker=None, market=None, title="同名报告", brief={})
    b = repository.create_report(session, report_type="company_deep_dive", subject_name="Tencent",
                                 ticker=None, market=None, title="同名报告", brief={})
    a.body_md = "# A"
    b.body_md = "# B"
    session.commit()
    export_a = export_report(session, a.id, "md", output_dir=tmp_path)
    export_b = export_report(session, b.id, "md", output_dir=tmp_path)
    assert export_a.file_path != export_b.file_path

from datetime import UTC, datetime

from step2quant.research import repository


def test_create_and_get_report(session):
    report = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Tencent",
        ticker="0700",
        market="HK",
        title=None,
        brief={"horizon": "3-5y"},
    )
    session.commit()

    loaded = repository.get_report(session, report.id)

    assert loaded is not None
    assert loaded.title == "Tencent 投资研究报告"
    assert loaded.status == "draft"


def test_list_reports_orders_newest_first(session):
    older = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Older",
        ticker=None,
        market=None,
        title=None,
        brief={},
    )
    newer = repository.create_report(
        session,
        report_type="company_deep_dive",
        subject_name="Newer",
        ticker=None,
        market=None,
        title=None,
        brief={},
    )
    session.flush()
    older.updated_at = datetime(2026, 1, 1, tzinfo=UTC)
    newer.updated_at = datetime(2026, 1, 2, tzinfo=UTC)
    session.commit()

    reports = repository.list_reports(session)

    assert [r.id for r in reports] == [newer.id, older.id]

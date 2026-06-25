from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from step2quant.core.models import ResearchReport


def default_report_title(subject_name: str) -> str:
    return f"{subject_name} 投资研究报告"


def create_report(
    s: Session,
    *,
    report_type: str,
    subject_name: str,
    ticker: str | None,
    market: str | None,
    title: str | None,
    brief: dict,
) -> ResearchReport:
    report = ResearchReport(
        report_type=report_type,
        subject_name=subject_name,
        ticker=ticker,
        market=market,
        title=title or default_report_title(subject_name),
        brief=brief,
        status="draft",
    )
    s.add(report)
    return report


def get_report(s: Session, report_id: UUID) -> ResearchReport | None:
    return s.scalars(
        select(ResearchReport)
        .where(ResearchReport.id == report_id)
        .options(
            selectinload(ResearchReport.agent_outputs),
            selectinload(ResearchReport.evidence_items),
            selectinload(ResearchReport.audits),
            selectinload(ResearchReport.exports),
        )
    ).first()


def list_reports(s: Session, *, limit: int = 50, offset: int = 0) -> list[ResearchReport]:
    return list(
        s.scalars(
            select(ResearchReport)
            .order_by(ResearchReport.updated_at.desc(), ResearchReport.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )

"""Background generation for research reports (web layer).

Generation runs the real LLM across many agents and can take minutes, so it must
not block the HTTP request. This module is the entrypoint scheduled via FastAPI
BackgroundTasks: it owns its own session, runs generation concurrently while
committing per-agent progress, and records a failure status if it crashes.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.research.generator import generate_report
from step2quant.research.repository import get_report


def run_report_generation(engine: Engine, report_id: UUID, user_notes: str | None) -> None:
    # expire_on_commit=False keeps ORM objects usable across the per-agent commits.
    session = Session(engine, expire_on_commit=False)
    try:
        generate_report(
            session,
            report_id,
            user_notes=user_notes,
            concurrent=True,
            commit_progress=True,
        )
        session.commit()
    except Exception as exc:  # noqa: BLE001 - background task must never raise
        session.rollback()
        report = get_report(session, report_id)
        if report is not None:
            report.status = "failed"
            report.error = f"generation crashed: {exc}"[:1000]
            session.commit()
    finally:
        session.close()

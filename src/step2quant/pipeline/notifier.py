from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

import click
import structlog
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from step2quant.core.db import session_scope
from step2quant.core.models import Article, DigestRun, Source
from step2quant.notification.email import EmailConfig, EmailSender
from step2quant.notification.renderer import (
    DigestFailure,
    DigestGroup,
    DigestPayload,
    build_subject,
    render_digest,
    should_send,
)

log = structlog.get_logger()


def build_digest_payload(session: Session, max_items: int) -> DigestPayload:
    rows = (
        session.query(Article)
        .filter(Article.digest_sent_at.is_(None))
        .order_by(Article.source_id, Article.published_at.desc().nullslast())
        .limit(max_items)
        .all()
    )
    by_source: dict[uuid.UUID, list[Article]] = {}
    for a in rows:
        by_source.setdefault(a.source_id, []).append(a)
    groups: list[DigestGroup] = []
    for source_id, items in by_source.items():
        src = session.get(Source, source_id)
        groups.append(DigestGroup(source=src, items=items))
    groups.sort(key=lambda g: g.source.name)
    payload = DigestPayload(run_date=str(date.today()), groups=groups, failures=[])
    # Detach all ORM objects so they remain readable after the session closes.
    # expunge preserves already-loaded column state; must happen before commit
    # (which would expire them) so the caller must not expunge again.
    session.expunge_all()
    return payload


def _collect_failures(
    session: Session, threshold: int
) -> tuple[list[DigestFailure], bool]:
    bad = (
        session.query(Source)
        .filter(Source.consecutive_failures > 0)
        .order_by(Source.consecutive_failures.desc())
        .all()
    )
    failures = [
        DigestFailure(source=s.name, error_short=(s.last_error or "")[:80])
        for s in bad
    ]
    alert = any(s.consecutive_failures >= threshold for s in bad)
    return failures, alert


def run_notifier(
    engine: Engine,
    *,
    email_config: EmailConfig,
    max_items: int = 200,
    empty_policy: str = "skip",
    subject_template: str = "step2Quant Daily — {date} · {count} new",
    alert_threshold: int = 3,
    sender_override: Any | None = None,
) -> None:
    with session_scope(engine) as s:
        payload = build_digest_payload(s, max_items=max_items)
        failures, alert = _collect_failures(s, alert_threshold)
        payload.failures = failures
        article_ids = [a.id for g in payload.groups for a in g.items]

    if not should_send(payload, empty_policy=empty_policy):
        log.info(
            "notifier.empty_digest_skipped",
            run_date=payload.run_date,
            failures=len(payload.failures),
        )
        with session_scope(engine) as s:
            s.add(DigestRun(article_count=0, status="empty"))
        return

    html, text = render_digest(payload)
    subject = build_subject(
        date=payload.run_date,
        count=payload.total,
        alert=alert,
        template=subject_template,
    )

    sender = sender_override or EmailSender(email_config)
    try:
        sender.send(subject=subject, html=html, text=text)
    except Exception as exc:
        log.error("notifier.send_failed", error=str(exc))
        with session_scope(engine) as s:
            s.add(
                DigestRun(
                    article_count=payload.total,
                    status="failed",
                    error=f"{type(exc).__name__}: {exc}"[:1000],
                )
            )
        raise

    # Atomicity: mark sent only after send succeeds
    with session_scope(engine) as s:
        s.query(Article).filter(Article.id.in_(article_ids)).update(
            {Article.digest_sent_at: datetime.now(UTC)},
            synchronize_session=False,
        )
        s.add(DigestRun(article_count=payload.total, status="success"))
    log.info("notifier.sent", count=payload.total, alert=alert)


@click.command()
@click.option(
    "--db-url",
    envvar="STEP2QUANT_DB_URL",
    default=None,
    help="Postgres URL. If unset, falls back to settings.db_url "
         "(which reads STEP2QUANT_DB_URL from config/secrets.env).",
)
def main(db_url: str | None) -> None:
    from step2quant.core.config import load_settings
    from step2quant.core.db import create_engine_from_url
    from step2quant.core.logging import configure_logging

    configure_logging()
    settings = load_settings()
    resolved_db_url = db_url or settings.db_url
    if settings.email is None:
        raise click.ClickException(
            "Email config missing — set STEP2QUANT_SMTP_HOST/FROM/TO in config/secrets.env"
        )
    cfg = EmailConfig(
        host=settings.email.host,
        port=settings.email.port,
        username=settings.email.username,
        password=settings.email.password,
        from_addr=settings.email.from_addr,
        to_addr=settings.email.to_addr,
    )
    engine = create_engine_from_url(resolved_db_url)
    run_notifier(
        engine,
        email_config=cfg,
        max_items=settings.notifier.max_per_digest,
        empty_policy=settings.notifier.empty_digest_policy,
        subject_template=settings.email.subject_template,
        alert_threshold=settings.notifier.alert_threshold,
    )


if __name__ == "__main__":
    main()

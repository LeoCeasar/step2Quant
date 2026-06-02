from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES = Path(__file__).parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=False,
    lstrip_blocks=False,
)


@dataclass
class DigestGroup:
    source: Any
    items: list[Any]


@dataclass
class DigestFailure:
    source: str
    error_short: str


@dataclass
class DigestPayload:
    run_date: str
    groups: list[DigestGroup] = field(default_factory=list)
    failures: list[DigestFailure] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(len(g.items) for g in self.groups)


def should_send(payload: DigestPayload, empty_policy: str = "skip") -> bool:
    return not (payload.total == 0 and empty_policy == "skip")


def render_digest(payload: DigestPayload) -> tuple[str, str]:
    ctx = {
        "run_date": payload.run_date,
        "groups": payload.groups,
        "failures": payload.failures,
        "total": payload.total,
        "source_count": len(payload.groups),
    }
    html = _env.get_template("digest.html.j2").render(**ctx)
    text = _env.get_template("digest.txt.j2").render(**ctx)
    return html, text


def build_subject(*, date: str, count: int, alert: bool, template: str) -> str:
    body = template.format(date=date, count=count)
    return f"[ALERT] {body}" if alert else body

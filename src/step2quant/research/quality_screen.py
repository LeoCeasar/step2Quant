from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CompanyQualityInput:
    name: str
    ticker: str | None
    metrics: dict[str, float]
    evidence_by_metric: dict[str, list[str]]
    governance_red_flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class QualityScreenResult:
    name: str
    ticker: str | None
    status: str
    score: int
    reasons: list[str]


@dataclass(frozen=True)
class ChecklistRow:
    item: str
    status: str
    evidence_ids: list[str]
    assumption: bool = False


def run_quality_screen(company: CompanyQualityInput) -> QualityScreenResult:
    reasons: list[str] = []
    if company.governance_red_flags:
        reasons.extend(
            f"governance red flag: {flag}" for flag in company.governance_red_flags
        )
        return QualityScreenResult(
            name=company.name,
            ticker=company.ticker,
            status="fail",
            score=0,
            reasons=reasons,
        )

    score = 0
    if company.metrics.get("roe", 0) >= 0.15:
        score += 35
    else:
        reasons.append("ROE below quality threshold")

    if company.metrics.get("debt_to_equity", 99) <= 0.5:
        score += 25
    else:
        reasons.append("debt level above quality threshold")

    if not company.evidence_by_metric.get("fcf"):
        reasons.append("missing FCF evidence")
        return QualityScreenResult(
            name=company.name,
            ticker=company.ticker,
            status="gray",
            score=score,
            reasons=reasons,
        )
    score += 30

    status = "pass" if score >= 80 else "gray"
    return QualityScreenResult(
        name=company.name,
        ticker=company.ticker,
        status=status,
        score=score,
        reasons=reasons,
    )


def rank_quality_screen(companies: list[CompanyQualityInput]) -> list[QualityScreenResult]:
    return sorted(
        [run_quality_screen(company) for company in companies],
        key=lambda result: result.score,
        reverse=True,
    )


def validate_checklist_rows(rows: list[ChecklistRow]) -> None:
    for row in rows:
        if not row.evidence_ids and not row.assumption:
            raise ValueError(f"checklist row requires evidence or assumption: {row.item}")


def build_deep_dive_candidates(results: list[QualityScreenResult]) -> list[dict[str, str | None]]:
    return [
        {"subject_name": result.name, "ticker": result.ticker}
        for result in results
        if result.status == "pass"
    ]

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class PortfolioHolding:
    ticker: str
    weight: float
    country: str
    sector: str
    thesis_status: str | None = None


@dataclass(frozen=True)
class ThesisRecord:
    subject_name: str
    original_thesis: str
    key_assumptions: list[str]
    kill_criteria: list[str]
    status: str
    evidence_updates: list[str]
    recommendation: str | None = None
    explicit_override: bool = False


def build_portfolio_review(holdings: list[PortfolioHolding]) -> dict:
    sorted_weights = sorted((holding.weight for holding in holdings), reverse=True)
    return {
        "top_weight": round(sorted_weights[0], 4) if sorted_weights else 0,
        "top_three_weight": round(sum(sorted_weights[:3]), 4),
        "country_exposure": _aggregate_exposure(holdings, "country"),
        "sector_exposure": _aggregate_exposure(holdings, "sector"),
        "thesis_health": {
            holding.ticker: holding.thesis_status or "needs_review" for holding in holdings
        },
        "cash_buffer_review": "report_only",
        "watchlist": [],
    }


def build_thesis_tracker(record: ThesisRecord) -> dict:
    if not record.kill_criteria:
        raise ValueError("thesis tracker requires kill criteria")
    if (
        record.status == "broken"
        and record.recommendation == "buy"
        and not record.explicit_override
    ):
        raise ValueError("broken thesis cannot recommend buy without explicit override")
    return {
        "subject_name": record.subject_name,
        "original_thesis": record.original_thesis,
        "key_assumptions": record.key_assumptions,
        "kill_criteria": record.kill_criteria,
        "status": record.status,
        "evidence_updates": record.evidence_updates,
        "recommendation": record.recommendation,
    }


def _aggregate_exposure(holdings: list[PortfolioHolding], field_name: str) -> dict[str, float]:
    exposure: dict[str, float] = defaultdict(float)
    for holding in holdings:
        exposure[getattr(holding, field_name)] += holding.weight
    return {key: round(value, 4) for key, value in exposure.items()}

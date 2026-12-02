from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PrivateCompanyClaim:
    claim_type: str
    text: str
    label: str
    source_url: str | None = None


@dataclass(frozen=True)
class ComparableCompanyEvidence:
    company_name: str
    ticker: str | None
    source_url: str


INFERRED_CLAIM_TYPES = {"tam", "revenue", "valuation"}


def build_private_company_context(
    *,
    company_name: str,
    ticker: str | None,
    claims: list[PrivateCompanyClaim],
    comparables: list[ComparableCompanyEvidence],
    has_financials: bool,
) -> dict:
    validate_private_company_claims(claims)
    for comparable in comparables:
        if not comparable.source_url:
            raise ValueError(
                f"source_url is required for comparable company: {comparable.company_name}"
            )

    confidence = "medium" if has_financials else "low"
    information_richness_grade = "B" if has_financials and comparables else "C"
    recommendation = "watch" if has_financials else "insufficient_data"
    return {
        "title": f"{company_name} 私营公司研究报告",
        "company_name": company_name,
        "ticker": ticker,
        "claims": claims,
        "comparables": comparables,
        "has_financials": has_financials,
        "confidence": confidence,
        "recommendation": recommendation,
        "information_richness_grade": information_richness_grade,
    }


def validate_private_company_claims(claims: list[PrivateCompanyClaim]) -> None:
    for claim in claims:
        if claim.claim_type in INFERRED_CLAIM_TYPES and claim.label != "assumption":
            raise ValueError(f"{claim.claim_type} must be marked as assumption")

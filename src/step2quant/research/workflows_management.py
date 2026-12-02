from __future__ import annotations

from dataclasses import dataclass

from step2quant.core.models import ResearchAudit


@dataclass(frozen=True)
class ManagementEvidence:
    id: str
    source_type: str
    title: str
    url: str


@dataclass(frozen=True)
class ManagementClaim:
    claim_type: str
    text: str
    evidence_ids: list[str]


def build_management_context(
    *,
    company_name: str,
    manager_name: str | None,
    evidence: list[ManagementEvidence],
    claims: list[ManagementClaim],
) -> dict:
    manager_scope = "named_manager" if manager_name else "company_level"
    subject = manager_name or f"{company_name} 管理层"
    return {
        "title": f"{company_name} 管理层深度报告",
        "company_name": company_name,
        "manager_name": manager_name,
        "manager_scope": manager_scope,
        "subject": subject,
        "evidence_count": len(evidence),
        "claims": claims,
    }


def audit_management_claims(
    *,
    evidence: list[ManagementEvidence],
    claims: list[ManagementClaim],
) -> list[ResearchAudit]:
    audits: list[ResearchAudit] = []
    evidence_by_id = {item.id: item for item in evidence}
    source_types = {item.source_type for item in evidence}
    if "official_governance" not in source_types:
        audits.append(
            ResearchAudit(
                status="warn",
                checks={"missing_governance_evidence": True},
                notes=(
                    "Management report lacks official proxy, annual report, "
                    "or governance filing evidence."
                ),
            )
        )

    for claim in claims:
        if claim.claim_type in {"insider_ownership", "compensation"} and not claim.evidence_ids:
            audits.append(
                ResearchAudit(
                    status="fail",
                    checks={
                        "management_claim_missing_evidence": True,
                        "claim_type": claim.claim_type,
                    },
                    notes=f"{claim.claim_type} claim requires evidence IDs.",
                )
            )
        if claim.claim_type == "capital_allocation_score":
            has_historical_decision = any(
                evidence_by_id[evidence_id].source_type == "historical_decision"
                for evidence_id in claim.evidence_ids
                if evidence_id in evidence_by_id
            )
            if not has_historical_decision:
                audits.append(
                    ResearchAudit(
                        status="fail",
                        checks={"missing_historical_decision_evidence": True},
                        notes="Capital allocation score requires historical decision evidence.",
                    )
                )
    return audits

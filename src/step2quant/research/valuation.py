from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ScenarioAssumption:
    name: str
    growth_rate: Decimal
    exit_pe: Decimal
    years: int


@dataclass(frozen=True)
class ScenarioValuation:
    name: str
    target_eps: Decimal
    target_price: Decimal
    assumptions: ScenarioAssumption


@dataclass(frozen=True)
class ValuationResult:
    status: str
    warnings: list[str]
    scenarios: list[ScenarioValuation]

    def __getitem__(self, index: int) -> ScenarioValuation:
        return self.scenarios[index]


@dataclass(frozen=True)
class WeightedTargetResult:
    weighted_target_price: Decimal | None
    expected_upside_pct: Decimal | None
    normalized_probabilities: list[Decimal]
    warnings: list[str]


@dataclass(frozen=True)
class ComparablePeer:
    name: str
    ticker: str
    metric_name: str
    metric_value: Decimal
    source_url: str


def calculate_three_scenario_valuation(
    *,
    eps: Decimal | None,
    assumptions: list[ScenarioAssumption],
) -> ValuationResult:
    if eps is None:
        return ValuationResult(
            status="blocked",
            warnings=["missing EPS metric evidence"],
            scenarios=[],
        )

    scenarios = []
    for assumption in assumptions:
        target_eps = eps * ((Decimal("1") + assumption.growth_rate) ** assumption.years)
        target_price = target_eps * assumption.exit_pe
        scenarios.append(
            ScenarioValuation(
                name=assumption.name,
                target_eps=target_eps.quantize(Decimal("0.01")),
                target_price=target_price.quantize(Decimal("0.01")),
                assumptions=assumption,
            )
        )
    return ValuationResult(status="ready", warnings=[], scenarios=scenarios)


def calculate_weighted_target(
    *,
    current_price: Decimal | None,
    scenarios: list[ScenarioValuation],
    probabilities: list[Decimal | None],
) -> WeightedTargetResult:
    warnings: list[str] = []
    if not scenarios:
        return WeightedTargetResult(None, None, [], warnings)
    if len(probabilities) != len(scenarios) or any(p is None for p in probabilities):
        return WeightedTargetResult(None, None, [], warnings)

    normalized = [p for p in probabilities if p is not None]
    total_probability = sum(normalized, Decimal("0"))
    if total_probability <= 0:
        return WeightedTargetResult(None, None, [], ["scenario probabilities must be positive"])
    if total_probability != Decimal("1"):
        warnings.append("scenario probabilities normalized to 1")
        normalized = [p / total_probability for p in normalized]

    weighted_target = sum(
        scenario.target_price * probability
        for scenario, probability in zip(scenarios, normalized, strict=True)
    ).quantize(Decimal("0.01"))
    expected_upside = None
    if current_price is not None and current_price > 0:
        expected_upside = (
            ((weighted_target / current_price) - Decimal("1")) * Decimal("100")
        ).quantize(Decimal("0.01"))
    return WeightedTargetResult(weighted_target, expected_upside, normalized, warnings)


def build_reverse_dcf(
    *,
    current_price: Decimal,
    current_fcf_per_share: Decimal,
    discount_rate: Decimal,
    terminal_multiple: Decimal,
    years: int,
) -> dict[str, str]:
    implied_growth = (
        (
            float(current_price)
            * ((1 + float(discount_rate)) ** years)
            / (float(current_fcf_per_share) * float(terminal_multiple))
        )
        ** (1 / years)
    ) - 1
    return {
        "current_price": _decimal_to_string(current_price),
        "current_fcf_per_share": _decimal_to_string(current_fcf_per_share),
        "discount_rate": _decimal_to_string(discount_rate),
        "terminal_multiple": _decimal_to_string(terminal_multiple),
        "years": str(years),
        "implied_growth_rate": f"{implied_growth:.4f}",
    }


def validate_comps(peers: list[ComparablePeer]) -> list[ComparablePeer]:
    for peer in peers:
        if not peer.source_url:
            raise ValueError(f"source_url is required for comparable peer: {peer.name}")
    return peers


def _decimal_to_string(value: Decimal) -> str:
    return format(value, "f")

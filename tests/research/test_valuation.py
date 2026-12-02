from decimal import Decimal

import pytest

from step2quant.research.valuation import (
    ComparablePeer,
    ScenarioAssumption,
    build_reverse_dcf,
    calculate_three_scenario_valuation,
    validate_comps,
)


def test_three_scenario_valuation_computes_target_eps_and_target_price():
    scenarios = calculate_three_scenario_valuation(
        eps=Decimal("10"),
        assumptions=[
            ScenarioAssumption(
                name="bear",
                growth_rate=Decimal("0.05"),
                exit_pe=Decimal("15"),
                years=2,
            ),
            ScenarioAssumption(
                name="base",
                growth_rate=Decimal("0.10"),
                exit_pe=Decimal("20"),
                years=2,
            ),
            ScenarioAssumption(
                name="bull",
                growth_rate=Decimal("0.15"),
                exit_pe=Decimal("25"),
                years=2,
            ),
        ],
    )

    assert scenarios[1].target_eps == Decimal("12.10")
    assert scenarios[1].target_price == Decimal("242.00")


def test_missing_eps_blocks_valuation_and_emits_warning():
    result = calculate_three_scenario_valuation(
        eps=None,
        assumptions=[
            ScenarioAssumption(
                name="base",
                growth_rate=Decimal("0.10"),
                exit_pe=Decimal("20"),
                years=2,
            )
        ],
    )

    assert result.status == "blocked"
    assert result.warnings == ["missing EPS metric evidence"]
    assert result.scenarios == []


def test_reverse_dcf_stores_implied_growth_and_discount_assumptions():
    reverse_dcf = build_reverse_dcf(
        current_price=Decimal("100"),
        current_fcf_per_share=Decimal("5"),
        discount_rate=Decimal("0.10"),
        terminal_multiple=Decimal("18"),
        years=5,
    )

    assert reverse_dcf["current_price"] == "100"
    assert reverse_dcf["discount_rate"] == "0.10"
    assert reverse_dcf["terminal_multiple"] == "18"
    assert "implied_growth_rate" in reverse_dcf


def test_comps_table_rejects_peer_rows_without_source_url():
    with pytest.raises(ValueError, match="source_url is required"):
        validate_comps(
            [
                ComparablePeer(
                    name="Peer A",
                    ticker="AAA",
                    metric_name="pe",
                    metric_value=Decimal("20"),
                    source_url="",
                )
            ]
        )

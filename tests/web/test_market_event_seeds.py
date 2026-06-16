from datetime import date

from step2quant.core.models import MarketEvent
from step2quant.events.seed import STRUCTURAL_MARKET_EVENT_SEEDS, seed_structural_market_events


def test_structural_market_event_seeds_are_chronological_and_sourced():
    dates = [item["event_date"] for item in STRUCTURAL_MARKET_EVENT_SEEDS]

    assert dates == sorted(dates)
    assert dates[0] == date(2008, 10, 31)
    assert dates[-1] >= date(2026, 3, 1)
    assert len(STRUCTURAL_MARKET_EVENT_SEEDS) >= 20
    assert all(0 <= item["regime_score"] <= 5 for item in STRUCTURAL_MARKET_EVENT_SEEDS)
    assert all(item["status"] == "confirmed" for item in STRUCTURAL_MARKET_EVENT_SEEDS)
    assert all(item["source_urls"] for item in STRUCTURAL_MARKET_EVENT_SEEDS)


def test_seed_structural_market_events_is_idempotent(session):
    inserted = seed_structural_market_events(session)
    session.commit()
    second = seed_structural_market_events(session)
    session.commit()

    rows = session.query(MarketEvent).all()

    assert inserted >= 20
    assert second == 0
    assert len(rows) == inserted


def test_seed_structural_market_events_contains_reviewed_impact_scores(session):
    seed_structural_market_events(session)
    session.commit()

    by_title = {event.title: event for event in session.query(MarketEvent).all()}

    assert by_title["Bitcoin white paper released"].regime_score == 5
    assert by_title["China bans virtual currency trading and mining"].regime_score == 5
    assert by_title["U.S. spot bitcoin ETPs approved"].regime_score == 5
    assert by_title["Tesla discloses bitcoin treasury allocation"].regime_score == 3

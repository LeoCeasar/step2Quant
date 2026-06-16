from datetime import date


def _event_payload(**overrides):
    payload = {
        "event_date": "2024-01-10",
        "end_date": "2024-01-12",
        "title": "Bitcoin spot ETF approved",
        "summary": "SEC approves spot bitcoin ETFs, opening a regulated access channel.",
        "event_type": "regulation",
        "region": "US",
        "asset_classes": ["crypto", "us_equity"],
        "impact_direction": "bullish",
        "regime_score": 4,
        "confidence": "high",
        "status": "confirmed",
        "source_urls": ["https://www.sec.gov/"],
        "notes": "Institutional access channel changed.",
        "assets": [
            {
                "symbol": "BTC",
                "market": "CRYPTO",
                "asset_name": "Bitcoin",
                "asset_class": "crypto",
                "relationship": "underlying",
                "metrics": {"post_return_20d": 0.12},
            },
            {
                "symbol": "COIN",
                "market": "US",
                "asset_name": "Coinbase",
                "asset_class": "us_equity",
                "relationship": "exchange",
            },
        ],
    }
    payload.update(overrides)
    return payload


def test_create_and_list_market_events(client):
    r = client.post("/api/events", json=_event_payload())
    assert r.status_code == 201, r.text
    event = r.json()
    assert event["title"] == "Bitcoin spot ETF approved"
    assert event["window_days"] == 3
    assert [a["symbol"] for a in event["assets"]] == ["BTC", "COIN"]

    listed = client.get("/api/events?asset_class=crypto&status=confirmed").json()
    assert [e["id"] for e in listed] == [event["id"]]

    detail = client.get(f"/api/events/{event['id']}").json()
    assert detail["source_urls"] == ["https://www.sec.gov/"]


def test_timeline_groups_multiple_events_in_same_period_and_filters_short_windows(client):
    client.post("/api/events", json=_event_payload(title="ETF approved", event_date="2024-01-10"))
    client.post(
        "/api/events",
        json=_event_payload(
            title="Court ruling",
            event_date="2024-01-11",
            end_date="2024-01-11",
            event_type="judicial",
            regime_score=3,
        ),
    )
    client.post(
        "/api/events",
        json=_event_payload(
            title="Long policy rollout",
            event_date="2024-02-01",
            end_date="2024-03-15",
            event_type="policy",
            regime_score=2,
            status="candidate",
        ),
    )

    grouped = client.get("/api/events/timeline?bucket=month").json()
    assert grouped[0]["period_label"] == "2024-01"
    assert grouped[1]["period_label"] == "2024-02"
    assert {e["title"] for e in grouped[0]["events"]} == {"ETF approved", "Court ruling"}

    short = client.get(
        "/api/events/timeline?bucket=month&short_window_only=true&max_window_days=3"
    ).json()
    assert [group["period_label"] for group in short] == ["2024-01"]
    assert {e["title"] for e in short[0]["events"]} == {"ETF approved", "Court ruling"}


def test_timeline_events_within_period_are_chronological(client):
    client.post("/api/events", json=_event_payload(title="Later catalyst", event_date="2024-01-20"))
    client.post(
        "/api/events",
        json=_event_payload(title="Earlier catalyst", event_date="2024-01-05"),
    )

    grouped = client.get("/api/events/timeline?bucket=month").json()

    assert grouped[0]["period_label"] == "2024-01"
    assert [event["title"] for event in grouped[0]["events"]] == [
        "Earlier catalyst",
        "Later catalyst",
    ]


def test_market_event_schema_defaults(client):
    r = client.post(
        "/api/events",
        json={
            "event_date": str(date(2026, 6, 16)),
            "title": "Stablecoin bill advances",
            "summary": "A regulatory catalyst candidate.",
        },
    )
    assert r.status_code == 201, r.text
    event = r.json()
    assert event["event_type"] == "other"
    assert event["asset_classes"] == []
    assert event["regime_score"] == 0
    assert event["status"] == "candidate"
    assert event["window_days"] == 1

def test_list_card_types_returns_seeded(client):
    res = client.get("/api/card-types")
    assert res.status_code == 200
    slugs = sorted(ct["slug"] for ct in res.json())
    assert slugs == ["basic", "strategy"]

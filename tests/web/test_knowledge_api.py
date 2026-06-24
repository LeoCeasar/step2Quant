def _make_domain(client, name="基础知识"):
    r = client.post("/api/domains", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def _make_topic(client, domain_id, name="趋势跟踪"):
    r = client.post("/api/topics", json={"domain_id": domain_id, "name": name})
    assert r.status_code == 201, r.text
    return r.json()


def test_domain_topic_card_happy_path(client):
    d = _make_domain(client)
    listed = client.get("/api/domains").json()
    assert any(x["id"] == d["id"] for x in listed)

    t = _make_topic(client, d["id"])
    topics = client.get(f"/api/domains/{d['slug']}/topics").json()
    assert [x["id"] for x in topics] == [t["id"]]

    r = client.post(
        "/api/cards", json={"topic_id": t["id"], "title": "Moving Average", "body_md": "ma"}
    )
    assert r.status_code == 201, r.text
    card = r.json()
    assert card["slug"] == "moving-average"

    cards = client.get(f"/api/topics/{t['id']}/cards").json()
    assert [c["id"] for c in cards] == [card["id"]]

    detail = client.get(f"/api/cards/{card['id']}").json()
    assert detail["title"] == "Moving Average"
    assert detail["linked_articles"] == []


def test_list_cards_returns_all_cards_by_updated_at_desc(client):
    d = _make_domain(client)
    t1 = _make_topic(client, d["id"], name="趋势跟踪")
    t2 = _make_topic(client, d["id"], name="风险管理")

    first = client.post(
        "/api/cards", json={"topic_id": t1["id"], "title": "Older Card", "body_md": "old"}
    ).json()
    second = client.post(
        "/api/cards", json={"topic_id": t2["id"], "title": "Newer Card", "body_md": "new"}
    ).json()
    client.patch(f"/api/cards/{first['id']}", json={"body_md": "updated"})

    r = client.get("/api/cards")
    assert r.status_code == 200, r.text
    cards = r.json()

    assert [card["id"] for card in cards] == [first["id"], second["id"]]
    assert cards[0]["updated_at"] >= cards[1]["updated_at"]


def test_card_collections_support_pagination(client):
    d = _make_domain(client)
    t1 = _make_topic(client, d["id"], name="趋势跟踪")
    t2 = _make_topic(client, d["id"], name="风险管理")
    card1 = client.post(
        "/api/cards", json={"topic_id": t1["id"], "title": "Paged Alpha", "body_md": "factor"}
    ).json()
    card2 = client.post(
        "/api/cards", json={"topic_id": t1["id"], "title": "Paged Beta", "body_md": "factor"}
    ).json()
    client.post(
        "/api/cards", json={"topic_id": t2["id"], "title": "Paged Gamma", "body_md": "factor"}
    )
    client.patch(f"/api/cards/{card1['id']}", json={"body_md": "factor updated"})

    all_cards = client.get("/api/cards?limit=2&offset=0").json()
    assert all_cards["total"] == 3
    assert all_cards["limit"] == 2
    assert all_cards["offset"] == 0
    assert len(all_cards["items"]) == 2

    topic_cards = client.get(f"/api/topics/{t1['id']}/cards?limit=1&offset=1").json()
    assert topic_cards["total"] == 2
    assert topic_cards["items"][0]["id"] == card2["id"]

    search_cards = client.get("/api/search?q=Paged&limit=1&offset=1").json()
    assert search_cards["total"] == 3
    assert len(search_cards["items"]) == 1


def test_domain_cards_returns_cards_from_all_topics(client):
    d1 = _make_domain(client, name="量化策略")
    t1 = _make_topic(client, d1["id"], name="趋势策略")
    t2 = _make_topic(client, d1["id"], name="均值回归")
    d2 = _make_domain(client, name="金融基础")
    t3 = _make_topic(client, d2["id"], name="统计")

    trend = client.post(
        "/api/cards", json={"topic_id": t1["id"], "title": "Trend Card", "body_md": "trend"}
    ).json()
    mean_reversion = client.post(
        "/api/cards", json={"topic_id": t2["id"], "title": "MR Card", "body_md": "mr"}
    ).json()
    client.post(
        "/api/cards", json={"topic_id": t3["id"], "title": "Other Card", "body_md": "other"}
    )
    client.patch(f"/api/cards/{trend['id']}", json={"body_md": "updated trend"})

    cards = client.get(f"/api/domains/{d1['slug']}/cards?limit=10&offset=0").json()

    assert cards["total"] == 2
    assert [card["id"] for card in cards["items"]] == [trend["id"], mean_reversion["id"]]


def test_duplicate_card_slug_returns_409(client):
    d = _make_domain(client, name="经典策略")
    t = _make_topic(client, d["id"])
    client.post("/api/cards", json={"topic_id": t["id"], "title": "Dup", "body_md": "a"})
    r = client.post("/api/cards", json={"topic_id": t["id"], "title": "Dup", "body_md": "b"})
    assert r.status_code == 409


def test_card_for_missing_topic_returns_404(client):
    import uuid

    r = client.post(
        "/api/cards", json={"topic_id": str(uuid.uuid4()), "title": "X", "body_md": "b"}
    )
    assert r.status_code == 404


def test_get_missing_card_returns_404(client):
    import uuid
    r = client.get(f"/api/cards/{uuid.uuid4()}")
    assert r.status_code == 404


def test_invalid_card_payload_returns_422(client):
    r = client.post("/api/cards", json={"title": "", "body_md": "b"})
    assert r.status_code == 422

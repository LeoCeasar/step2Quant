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

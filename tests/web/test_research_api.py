def test_create_list_get_and_generate_research_report(client):
    create = client.post(
        "/api/research/reports",
        json={"subject_name": "Tencent", "ticker": "0700", "market": "HK"},
    )
    assert create.status_code == 201, create.text
    report = create.json()
    assert report["status"] == "draft"

    listed = client.get("/api/research/reports").json()
    assert [item["id"] for item in listed] == [report["id"]]

    generated = client.post(
        f"/api/research/reports/{report['id']}/generate",
        json={"user_notes": "关注微信生态"},
    )
    assert generated.status_code == 200, generated.text
    # Async: returns immediately as "generating"; TestClient runs the background
    # task synchronously, so the finished report is available on the next request.
    assert generated.json()["status"] == "generating"

    detail = client.get(f"/api/research/reports/{report['id']}").json()
    assert detail["status"] == "ready"
    assert "## 一句话结论" in detail["body_md"]
    assert detail["agent_outputs"]
    assert detail["audits"]

    fetched = client.get(f"/api/research/reports/{report['id']}").json()
    assert fetched["id"] == report["id"]


def test_generate_is_async_and_status_endpoint_reports_progress(client):
    create = client.post(
        "/api/research/reports",
        json={"subject_name": "Tencent", "ticker": "0700", "market": "HK"},
    )
    report_id = create.json()["id"]

    generated = client.post(f"/api/research/reports/{report_id}/generate", json={})
    assert generated.status_code == 200
    assert generated.json()["status"] == "generating"

    status = client.get(f"/api/research/reports/{report_id}/status")
    assert status.status_code == 200
    body = status.json()
    assert set(body) == {"status", "completed", "total", "running"}
    # Background task ran synchronously under the TestClient → finished.
    assert body["status"] == "ready"
    assert body["total"] > 0
    assert body["completed"] == body["total"]
    assert body["running"] == []


def test_status_endpoint_404_for_unknown_report(client):
    import uuid

    missing = client.get(f"/api/research/reports/{uuid.uuid4()}/status")
    assert missing.status_code == 404

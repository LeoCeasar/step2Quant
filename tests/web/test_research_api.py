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
    detail = generated.json()
    assert detail["status"] == "ready"
    assert "## 一句话结论" in detail["body_md"]
    assert detail["agent_outputs"]
    assert detail["audits"]

    fetched = client.get(f"/api/research/reports/{report['id']}").json()
    assert fetched["id"] == report["id"]

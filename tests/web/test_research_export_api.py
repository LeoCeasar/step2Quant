def test_create_export_after_generating_report(client):
    created = client.post("/api/research/reports", json={"subject_name": "Tencent"}).json()
    client.post(f"/api/research/reports/{created['id']}/generate", json={})

    exported = client.post(f"/api/research/reports/{created['id']}/exports/md")

    assert exported.status_code == 200, exported.text
    assert exported.json()["exports"][0]["format"] == "md"

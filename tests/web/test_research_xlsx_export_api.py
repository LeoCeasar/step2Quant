def test_create_and_download_xlsx_export(client):
    created = client.post("/api/research/reports", json={"subject_name": "Tencent"}).json()
    client.post(f"/api/research/reports/{created['id']}/generate", json={})

    exported = client.post(f"/api/research/reports/{created['id']}/exports/xlsx")

    assert exported.status_code == 200, exported.text
    assert any(item["format"] == "xlsx" for item in exported.json()["exports"])

    downloaded = client.get(f"/api/research/reports/{created['id']}/exports/xlsx")
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

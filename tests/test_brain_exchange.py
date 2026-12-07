from __future__ import annotations


def test_any_llm_can_read_shared_artifacts_without_copy_paste(monkeypatch, tmp_path):
    import webapp
    monkeypatch.setattr(webapp, "service", webapp.BrainService(tmp_path))
    client = webapp.app.test_client()
    response = client.get("/api/brain/exchange")
    assert response.status_code == 200
    catalog = response.get_json()
    item = next(item for item in catalog["items"] if item["id"] == "cr7-v7-1-audit")
    assert item["verified"] is False
    face = next(file for file in item["files"] if file["name"] == "06_face_front.png")
    assert face["url"].startswith("http://localhost/static/brain_exchange/")
    assert client.get("/static/brain_exchange/cr7-v7-1-audit/06_face_front.png").status_code == 200
    text = client.get("/api/brain/artifact?path=cr7-v7-1-audit/summary.txt")
    assert text.status_code == 200
    assert "Armatures: NINGUNO" in text.get_data(as_text=True)
    assert client.get("/api/brain/artifact?path=../index.json").status_code == 404
    handoff = client.get("/api/brain/handoff.md").get_data(as_text=True)
    assert "/api/brain/exchange" in handoff
    rpc = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "brain_exchange", "arguments": {}}})
    assert rpc.status_code == 200
    assert "cr7-v7-1-audit" in rpc.get_json()["result"]["content"][0]["text"]
    read = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "brain_read_artifact", "arguments": {"path": "cr7-v7-1-audit/summary.txt"}}})
    assert "192591" in read.get_json()["result"]["content"][0]["text"]

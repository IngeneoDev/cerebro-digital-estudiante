from __future__ import annotations


def test_public_agent_discovery_and_cors(monkeypatch, tmp_path):
    import webapp
    monkeypatch.setattr(webapp, "service", webapp.BrainService(tmp_path))
    monkeypatch.delenv("ESTUDIANTE_BRAIN_TOKEN", raising=False)
    client = webapp.app.test_client()
    for path in ("/agents", "/llms.txt", "/openapi.json", "/robots.txt", "/api/brain/capabilities"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["Access-Control-Allow-Origin"] == "*"
    assert client.get("/agents").data.startswith(b"<!doctype html>")
    assert client.get("/openapi.json").get_json()["openapi"] == "3.0.3"
    assert "/api/brain/teach" in client.get("/openapi.json").get_json()["paths"]
    preflight = client.options("/api/brain/teach", headers={"Origin": "https://claude.ai", "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 200
    assert "POST" in preflight.headers["Access-Control-Allow-Methods"]

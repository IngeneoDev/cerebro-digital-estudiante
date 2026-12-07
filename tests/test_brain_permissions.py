from __future__ import annotations


def test_public_reads_identified_proposals_and_protected_verification(monkeypatch, tmp_path):
    import webapp
    monkeypatch.setattr(webapp, "service", webapp.BrainService(tmp_path))
    monkeypatch.delenv("ESTUDIANTE_BRAIN_TOKEN", raising=False)
    client = webapp.app.test_client()
    assert client.get("/api/brain/snapshot").status_code == 200
    assert client.get("/api/brain/handoff.md").status_code == 200
    base = {"task_id": "T12", "tool": "blender.cr7", "op": "build_footballer", "outcome": "partial", "cause": "Propuesta", "verified": False}
    assert client.post("/api/brain/teach", json=base).status_code == 400
    identified = {**base, "agent": "claude", "model": "test", "external_id": "proposal-001"}
    assert client.post("/api/brain/teach", json=identified).status_code == 200
    verified = {**identified, "external_id": "verified-001", "verified": True, "outcome": "ok"}
    assert client.post("/api/brain/teach", json=verified).status_code == 401
    monkeypatch.setenv("ESTUDIANTE_BRAIN_TOKEN", "secret-test")
    assert client.post("/api/brain/teach", json=verified).status_code == 401
    assert client.post("/api/brain/teach", json=verified, headers={"Authorization": "Bearer secret-test"}).status_code == 200
    assert client.post("/api/brain/evolve", json={"action": "reflect"}).status_code == 401
    assert client.post("/api/reset", json={}).status_code == 401

from __future__ import annotations

from estudiante.web_service import BrainService


TEACHING = {
    "backend": "C3",
    "task_id": "T12",
    "tool": "blender.cr7",
    "op": "build_footballer",
    "params": {"variant": 1},
    "context_tags": ["blender", "football", "video"],
    "outcome": "ok",
    "cause": "Render verificado con paleta y cobertura.",
    "remedy": "Usar 16 samples para CPU gratuita.",
    "verified": True,
    "agent": "grok",
    "model": "grok-test",
    "prompt": "Continuar el avatar experto.",
    "evidence": {"artifact": "/artifacts/C3/T12/T12_v1/cr7.png"},
    "external_id": "grok-lesson-1",
}


def test_external_agent_can_consult_teach_and_reuse_expertise(tmp_path):
    service = BrainService(tmp_path)
    try:
        consultation = service.brain_consult(
            backend="C3",
            task_id="T12",
            tool="blender.cr7",
            op="build_footballer",
            params={"variant": 1},
            context_tags=["blender", "football"],
            agent="grok",
            model="grok-test",
        )
        assert 0 <= consultation["risk"] <= 1

        taught = service.brain_teach(**TEACHING)
        assert taught["added"] is True
        assert taught["contribution"]["agent"] == "grok"
        assert taught["brain"]["learning_mode"] == "refuerzo_positivo"

        duplicate = service.brain_teach(**TEACHING)
        assert duplicate["added"] is False
        assert duplicate["episode_id"] == taught["episode_id"]

        expertise = service.brain_expertise("C3", skill="football")
        assert expertise["episodes"]
        assert expertise["lessons"]
        assert expertise["contributions"][0]["model"] == "grok-test"

        handoff = service.brain_handoff("C3", skill="football")
        assert "agente LLM" in handoff["handoff_markdown"]
        assert "/api/brain/teach" in handoff["handoff_markdown"]
    finally:
        service.close()


def test_brain_api_routes_and_optional_token(tmp_path, monkeypatch):
    import webapp

    monkeypatch.setattr(webapp, "service", BrainService(tmp_path / "web"))
    monkeypatch.delenv("ESTUDIANTE_BRAIN_TOKEN", raising=False)
    client = webapp.app.test_client()

    capabilities = client.get("/api/brain/capabilities?backend=C3")
    assert capabilities.status_code == 200
    assert capabilities.get_json()["shared"] is True
    assert capabilities.get_json()["auth_required"] is False
    initial_state = client.get("/api/state?backend=C3").get_json()
    assert initial_state["agent_master"]["available"] is True
    assert "sandbox" in initial_state["agent_master"]["origin"]
    assert initial_state["agent_master"]["verification"]["passed"] is True
    assert "/static/verified/cr7_v6/" in initial_state["agent_master"]["image"]
    assert initial_state["agent_master"]["hands_image"].endswith("cr7_hands.png")
    assert initial_state["agent_master"]["verification"]["metrics"]["symmetry_pairs"] >= 20

    monkeypatch.setenv("ESTUDIANTE_BRAIN_TOKEN", "secret-test")
    auth = {"Authorization": "Bearer secret-test"}
    taught = client.post("/api/brain/teach", json=TEACHING, headers=auth)
    assert taught.status_code == 200
    assert taught.get_json()["added"] is True
    assert client.get("/api/brain/snapshot?backend=C3").get_json()["contributions"]
    assert client.get("/api/brain/handoff.md?backend=C3&skill=football").status_code == 200
    evolution = client.get("/api/brain/evolution?backend=C3")
    assert evolution.status_code == 200
    assert evolution.get_json()["curriculum"]["current_level"] == 1
    preview = client.post("/api/preview", json={"backend": "C3", "task_id": "T12", "variant": 4, "plan_mode": "safe"})
    assert preview.status_code == 200
    assert preview.get_json()["action"]["params"]["detail"] == "macroscopic"
    benchmark = client.post("/api/brain/evolve", json={"backend": "C3", "action": "benchmark", "mutation_id": "mut-kc-neurogenesis-32"}, headers=auth)
    assert benchmark.status_code == 200
    evidence = benchmark.get_json()["benchmark"]
    assert evidence["benchmark_passed"] is True
    applied = client.post("/api/brain/evolve", json={
        "backend": "C3", "action": "apply_mutation", "mutation_id": "mut-kc-neurogenesis-32",
        "verified": True, "evidence": {"benchmark_sha256": evidence["benchmark_sha256"]},
    }, headers=auth)
    assert applied.status_code == 200
    assert applied.get_json()["evolution"]["core"]["n_kc"] == 2032

    assert client.get("/api/brain/capabilities").get_json()["auth_required"] is False
    assert client.get("/api/brain/snapshot").status_code == 200
    authorized = client.get("/api/brain/snapshot", headers={"Authorization": "Bearer secret-test"})
    assert authorized.status_code == 200
    webapp.service.close()

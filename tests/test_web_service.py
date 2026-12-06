from __future__ import annotations

from bench.scenario import TASKS, risky_action
from estudiante.web_service import BrainService


def test_web_service_records_verified_learning(tmp_path):
    service = BrainService(tmp_path)
    try:
        result = service.run(backend="C3", task_id="T01", variant=1, plan_mode="safe", instruction="Etiquetar con regla verificada")
        assert result["event"]["outcome"] == "ok"
        assert result["state"]["metrics"]["episodes"] == 1
        assert result["state"]["metrics"]["verified_lessons"] == 1
        assert result["state"]["core"] is not None
    finally:
        service.close()


def test_simulated_failure_changes_lite_core_and_persists(tmp_path):
    service = BrainService(tmp_path)
    try:
        failed = service.run(backend="C3", task_id="T01", variant=1, plan_mode="risky", instruction="Enseñar error de etiqueta")
        assert failed["event"]["simulated"] is True
        assert failed["event"]["outcome"] == "fail"
        action = risky_action(next(task for task in TASKS if task.task_id == "T01"), 2)
        response = service.get("C3").consult("T01", action)
        assert response.risk > 0.55
    finally:
        service.close()

    restored = BrainService(tmp_path)
    try:
        action = risky_action(next(task for task in TASKS if task.task_id == "T01"), 2)
        assert restored.get("C3").consult("T01", action).risk > 0.55
    finally:
        restored.close()


def test_service_handles_requests_from_multiple_threads(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    service = BrainService(tmp_path)
    try:
        service.run(backend="C3", task_id="T01", variant=1, plan_mode="safe", instruction="prueba concurrente")
        with ThreadPoolExecutor(max_workers=4) as pool:
            states = list(pool.map(lambda _: service.state("C3"), range(8)))
        assert all(state["metrics"]["episodes"] == 1 for state in states)
    finally:
        service.close()


def test_flask_console_routes(tmp_path, monkeypatch):
    import webapp

    monkeypatch.setattr(webapp, "service", BrainService(tmp_path / "web"))
    client = webapp.app.test_client()
    home = client.get("/")
    assert home.status_code == 200
    html = home.get_data(as_text=True)
    assert 'id="liveResult"' in html
    assert 'id="masterSwitch"' in html
    assert '1 · Prompt' in html
    assert 'Crea un clon digital en 3D de CR7' in html
    assert 'Comparativa · Foto original · Maestro · Estudiante' in html
    assert 'id="referenceImage"' in html and 'id="teacherImage"' in html
    assert 'id="teacherImage"' in html
    assert 'id="revealBtn"' in html
    assert 'id="resultImage"' in html and 'hidden style=' in html
    assert 'id="masterProvider"' in html
    assert 'id="masterLike"' in html and 'id="studentDislike"' in html
    assert 'id="researchUrls"' in html and 'id="researchDetails"' in html
    assert 'id="syncPanel"' in html and 'id="syncSteps"' in html
    assert 'id="syncAgentBtn"' in html and "/api/run/start" in html
    assert "T13" in html and "Playwright" in html
    assert client.get("/static/maestro/cr7_maestro.png").status_code == 200
    assert client.get("/api/master/status").get_json()["configured"] is False
    configured = client.post("/api/master/config", json={"provider": "openai", "model": "gpt-4.1-mini", "api_key": "test-secret"})
    assert configured.status_code == 200
    assert configured.get_json()["config"]["configured"] is True
    assert "test-secret" not in configured.get_data(as_text=True)
    assert client.get("/brain3d").status_code == 200
    assert client.get("/cortex3d").status_code == 200
    assert client.get("/thor").status_code == 200
    assert client.get("/api/thor-evidence").get_json()["available"] is True
    preview = client.post("/api/preview", json={"backend": "C3", "task_id": "T11", "variant": 2, "plan_mode": "risky"})
    assert preview.status_code == 200
    assert preview.get_json()["action"]["params"]["detail"] == "low"
    assert client.get("/api/health").get_json()["status"] == "ok"
    invalid_research = client.post("/api/run", json={"backend": "C3", "task_id": "T13", "variant": 1, "plan_mode": "safe", "instruction": "Investigar sin fuente"})
    assert invalid_research.status_code == 200
    invalid_event = invalid_research.get_json()["event"]
    assert invalid_event["outcome"] == "fail"
    assert invalid_event["error_class"] == "url_policy_rejected"
    assert invalid_event["steps"]
    response = client.post("/api/run", json={"backend": "C3", "task_id": "T01", "variant": 1, "plan_mode": "safe", "instruction": "prueba"})
    assert response.status_code == 200
    assert response.get_json()["state"]["metrics"]["episodes"] == 2
    outbox = client.post("/api/maestro/outbox", json={"backend": "C3", "task_id": "T12", "prompt": "Enseña CR7 con la foto de referencia"})
    assert outbox.status_code == 200
    item = outbox.get_json()["item"]
    assert item["status"] == "pending"
    assert client.get("/api/maestro/outbox").get_json()["items"][0]["id"] == item["id"]
    updated = client.post("/api/maestro/update", json={"id": item["id"], "status": "completed", "note": "procesado"})
    assert updated.get_json()["item"]["status"] == "completed"
    webapp.service.get("C3").memory.add_master_run(run_id="master-route", task_id="T12", prompt="CR7", provider="openai", model="test", status="completed")
    rated = client.post("/api/feedback", json={"target": "master", "run_id": "master-route", "rating": 1})
    assert rated.status_code == 200
    assert rated.get_json()["state"]["master"]["latest"]["rating"] == 1
    started = client.post("/api/run/start", json={"backend": "C3", "task_id": "T01", "variant": 1, "prompt": "Prompt solo desde la web"})
    assert started.status_code == 202
    job_id = started.get_json()["job"]["id"]
    import time
    for _ in range(100):
        job = client.get(f"/api/jobs/{job_id}").get_json()
        if job["status"] == "completed":
            break
        time.sleep(0.02)
    assert job["status"] == "completed"
    assert job["event"]["instruction"] == "Prompt solo desde la web"
    synced = client.post("/api/agent/sync", json={"backend": "C3"})
    assert synced.status_code == 200
    assert synced.get_json()["added"] == 2
    assert client.post("/api/agent/sync", json={"backend": "C3"}).get_json()["added"] == 0
    assert client.get("/api/sync?backend=C3").get_json()["trace"]
    webapp.service.close()

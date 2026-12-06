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
    assert 'id="runBtn" disabled' in html
    assert 'Construye un clon digital en 3D de Thor' in html
    assert 'Resultado del Estudiante' in html
    assert client.get("/brain3d").status_code == 200
    assert client.get("/cortex3d").status_code == 200
    assert client.get("/thor").status_code == 200
    assert client.get("/api/thor-evidence").get_json()["available"] is True
    preview = client.post("/api/preview", json={"backend": "C3", "task_id": "T11", "variant": 2, "plan_mode": "risky"})
    assert preview.status_code == 200
    assert preview.get_json()["action"]["params"]["detail"] == "low"
    assert client.get("/api/health").get_json()["status"] == "ok"
    response = client.post("/api/run", json={"backend": "C3", "task_id": "T01", "variant": 1, "plan_mode": "safe", "instruction": "prueba"})
    assert response.status_code == 200
    assert response.get_json()["state"]["metrics"]["episodes"] == 1
    webapp.service.close()

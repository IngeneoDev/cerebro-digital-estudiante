from __future__ import annotations

import time

from estudiante.errors import OperationalErrorInfo
from estudiante.tasks import TaskRun
from estudiante.web_service import BrainService


def test_run_persists_every_step_and_delivers_an_artifact(tmp_path):
    service = BrainService(tmp_path)
    try:
        result = service.run(backend="C3", task_id="T01", variant=1, plan_mode="safe", instruction="Etiquetar correos")
        event = result["event"]
        stages = [step["stage"] for step in event["steps"]]
        assert {"prompt", "preflight", "brain", "task", "verification", "episode", "learning", "artifact"} <= set(stages)
        assert event["outcome"] == "ok"
        assert event["brain"]["learning_mode"] == "refuerzo_positivo"
        assert event["artifacts"]
        assert event["artifacts"][0]["name"] == "summary.json"
        assert event["artifacts"][0]["url"].startswith("/artifacts/C3/T01/T01_v1/")
        assert result["state"]["trace"]
        assert result["state"]["metrics"]["episodes"] == 1
    finally:
        service.close()


def test_operational_dependency_error_is_classified_and_taught(tmp_path, monkeypatch):
    service = BrainService(tmp_path)

    def failed_research(*args, **kwargs):
        kwargs["step_callback"](
            stage="dependency",
            status="error",
            title="Playwright no está instalado",
            detail="ModuleNotFoundError: No module named 'playwright'",
            source="Playwright",
        )
        return TaskRun(
            task_id="T13",
            variant=1,
            backend="",
            passed=False,
            elapsed_ms=1.0,
            checks={"playwright_engine": False},
            metrics={},
            human_sample_required=False,
            notes="Instalar Playwright",
            exception="ModuleNotFoundError: No module named 'playwright'",
            error_class="playwright_not_installed",
            error_detail="[REAL] ModuleNotFoundError: No module named 'playwright'",
        )

    monkeypatch.setattr("estudiante.web_service.run_environment_task", failed_research)
    try:
        result = service.run(
            backend="C3",
            task_id="T13",
            variant=1,
            plan_mode="safe",
            instruction="Investiga una fuente",
            urls=["http://127.0.0.1"],
            allow_private=True,
        )
        event = result["event"]
        assert event["outcome"] == "fail"
        assert event["error_class"] == "playwright_not_installed"
        assert event["brain"]["learning_mode"] == "castigo"
        assert event["brain"]["changed_synapses"] > 0
        assert any(step["status"] == "error" and step["stage"] == "dependency" for step in event["steps"])
        assert result["state"]["metrics"]["operational_errors"] == 1
    finally:
        service.close()


def test_brain_recognizes_the_same_missing_dependency_on_retry(tmp_path, monkeypatch):
    service = BrainService(tmp_path)
    info = OperationalErrorInfo(
        "chromium_not_installed",
        "[REAL] Chromium no está instalado.",
        "Ejecutar playwright install chromium.",
        {"dependency": "chromium"},
    )
    monkeypatch.setattr(
        service,
        "_runtime_diagnostics",
        lambda **kwargs: (["http://127.0.0.1"], {"python": "3.13", "playwright": True, "chromium": False}, info),
    )
    try:
        first = service.run(backend="C3", task_id="T13", variant=1, instruction="Investiga", urls=["http://127.0.0.1"], allow_private=True)
        second = service.run(backend="C3", task_id="T13", variant=1, instruction="Investiga", urls=["http://127.0.0.1"], allow_private=True)
        assert first["event"]["error_class"] == "chromium_not_installed"
        assert second["event"]["error_class"] == "chromium_not_installed"
        assert second["event"]["risk"] > first["event"]["risk"]
        assert second["event"]["brain"]["repeated_error"] is True
    finally:
        service.close()


def test_background_job_returns_the_finished_result(tmp_path):
    service = BrainService(tmp_path)
    try:
        started = service.start_run(backend="C3", task_id="T01", variant=1, plan_mode="safe", instruction="Tarea en segundo plano")
        job_id = started["job"]["id"]
        deadline = time.time() + 10
        while time.time() < deadline:
            job = service.job_status(job_id)
            if job["status"] == "completed":
                break
            if job["status"] == "error":
                raise AssertionError(job["error"])
            time.sleep(0.05)
        else:
            raise AssertionError("El trabajo no terminó")
        assert job["event"]["outcome"] == "ok"
        assert job["event"]["artifacts"]
        assert job["state"]["trace"]
    finally:
        service.close()


def test_agent_lessons_sync_is_idempotent(tmp_path):
    service = BrainService(tmp_path)
    try:
        first = service.sync_agent_lessons("C3")
        second = service.sync_agent_lessons("C3")
        assert first["added"] == 2
        assert second["added"] == 0
        assert first["state"]["metrics"]["episodes"] == 4
        assert any(step["source"] == "agente" for step in first["state"]["trace"])
    finally:
        service.close()

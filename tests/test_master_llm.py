from __future__ import annotations

from types import SimpleNamespace

from estudiante.master_llm import MasterNotConfigured, load_config
from estudiante.web_service import BrainService


def test_master_requires_explicit_provider_credentials(tmp_path):
    service = BrainService(tmp_path)
    try:
        assert load_config(tmp_path).configured is False
        try:
            service.run_master(prompt="Construye CR7")
        except MasterNotConfigured:
            pass
        else:
            raise AssertionError("El maestro no debe ejecutarse sin clave API")
        status = service.configure_master(provider="openai", model="gpt-4.1-mini", api_key="test-secret")
        assert status["configured"] is True
        assert "test-secret" not in str(status)
        assert load_config(tmp_path).api_key == "test-secret"
    finally:
        service.close()


def test_master_feedback_creates_a_liked_learning_source(tmp_path):
    service = BrainService(tmp_path)
    try:
        client = service.get("C3")
        client.memory.add_master_run(run_id="master-test", task_id="T12", prompt="CR7", provider="openai", model="test", status="completed")
        service.rate(target="master", run_id="master-test", rating=1)
        assert client.memory.latest_master_run("T12", rating=1)["id"] == "master-test"
        service.rate(target="master", run_id="master-test", rating=-1)
        assert client.memory.latest_master_run("T12", rating=1) is None
    finally:
        service.close()


def test_student_episode_records_the_liked_master_source(tmp_path, monkeypatch):
    service = BrainService(tmp_path)
    try:
        client = service.get("C3")
        client.memory.add_master_run(run_id="master-source", task_id="T12", prompt="CR7", provider="gemini", model="test", status="completed")
        service.rate(target="master", run_id="master-source", rating=1)
        monkeypatch.setattr(
            "estudiante.web_service.run_environment_task",
            lambda *args, **kwargs: SimpleNamespace(passed=True, checks={"ok": True}, metrics={}, exception=None),
        )
        result = service.run(backend="C3", task_id="T12", variant=1, plan_mode="safe", instruction="CR7")
        assert result["event"]["learning_source"]["id"] == "master-source"
        episode = client.memory.get_episode(result["event"]["id"])
        assert episode.action_signature.params["teacher_source"] == "master-source"
    finally:
        service.close()

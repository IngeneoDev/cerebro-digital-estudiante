from __future__ import annotations

import pytest

from estudiante.web_service import BrainService


def test_research_uses_student_brain_and_persists_learning(tmp_path, local_site):
    service = BrainService(tmp_path)
    try:
        result = service.run(
            backend="C3",
            task_id="T13",
            variant=1,
            plan_mode="safe",
            instruction="Investiga la fuente local y guarda evidencia.",
            urls=[local_site],
            allow_private=True,
        )
        event = result["event"]
        assert event["outcome"] == "ok"
        assert event["environment_passed"] is True
        assert event["brain"]["active_kc"]
        assert result["state"]["research"]["available"] is True
        assert result["state"]["metrics"]["episodes"] == 1
        assert result["state"]["metrics"]["verified_lessons"] == 1
        episode = service.get("C3").memory.get_episode(event["id"])
        assert episode.action_signature.tool == "browser.research"
        assert episode.action_signature.params["targets"] == [local_site]

        failed = service.run(
            backend="C3",
            task_id="T13",
            variant=1,
            plan_mode="risky",
            instruction="Enseñar una comprobación de evidencia insuficiente.",
            urls=[local_site],
            allow_private=True,
        )
        assert failed["event"]["simulated"] is True
        assert failed["event"]["outcome"] == "fail"
        assert failed["event"]["brain"]["current_risk"] > 0.55
    finally:
        service.close()

    restored = BrainService(tmp_path)
    try:
        state = restored.state("C3")
        assert state["metrics"]["episodes"] == 2
        assert state["research"]["brain"]["current_risk"] > 0.55
        assert state["research"]["brain"]["changed_synapses"] > 0
    finally:
        restored.close()


def test_research_state_tracks_latest_variant(tmp_path, local_site):
    service = BrainService(tmp_path)
    try:
        result = service.run(
            backend="C3",
            task_id="T13",
            variant=2,
            instruction="Contrasta dos fuentes.",
            urls=[local_site, local_site + "/second"],
            allow_private=True,
        )
        assert result["event"]["outcome"] == "ok"
        assert "/T13_v2/" in result["state"]["research"]["image"]
        assert len(result["state"]["research"]["pages"]) == 2
    finally:
        service.close()


def test_public_api_rejects_and_teaches_private_research_targets(tmp_path):
    service = BrainService(tmp_path)
    try:
        result = service.run(backend="C3", task_id="T13", variant=1, instruction="Investiga", urls=["http://127.0.0.1"])
        event = result["event"]
        assert event["outcome"] == "fail"
        assert event["error_class"] == "url_policy_rejected"
        assert event["environment_passed"] is False
        assert event["brain"]["learning_mode"] == "castigo"
        assert any(step["status"] == "error" for step in event["steps"])
        assert result["state"]["metrics"]["episodes"] == 1
        assert result["state"]["metrics"]["operational_errors"] == 1
    finally:
        service.close()

from __future__ import annotations

from estudiante.cortical_hypothesis import observe
from estudiante.tasks import run_task


def test_thor_has_three_deterministic_visual_variants(tmp_path):
    results = [run_task("T11", variant=variant, workspace=tmp_path) for variant in (1, 2, 3)]
    assert all(result.passed for result in results), [result.exception or result.checks for result in results]
    assert {tuple(result.metrics["size"]) for result in results} == {(640, 720)}
    for result in results:
        assert result.metrics["objects"] >= 18
        assert result.metrics["materials"] >= 8


def test_cortical_model_disclaims_biology_and_grows_only_with_evidence(tmp_path):
    service_dir = tmp_path / "web"
    from estudiante.web_service import BrainService

    service = BrainService(service_dir)
    try:
        empty = service.state("C3")["cortical"]
        assert empty["biological_validation"] is False
        assert empty["anatomical_homology_claimed"] is False
        service.run(backend="C3", task_id="T01", variant=1, plan_mode="safe")
        state = service.state("C3")
        assert state["cortical"]["verified_lessons"] == 1
        assert state["cortical"]["total_neurons"] == empty["total_neurons"] + 24 + 64 + 8 + 4
        assert state["cortical"]["total_synapses"] == empty["total_synapses"] + 256
        artifact_dir = service.workspace_dir / "C3" / "T11" / "T11_v1"
        artifact_dir.mkdir(parents=True)
        (artifact_dir / "thor.png").write_bytes(b"png")
        (artifact_dir / "thor.blend").write_bytes(b"blend")
        assert service.state("C3")["thor"]["available"] is True
        evidence = service.thor_evidence("C3")
        assert evidence["available"] is True
        assert evidence["neutral_mean_risk"] == evidence["learned_mean_risk"]
        # El refuerzo positivo de T01 puede modificar otras KC→MBON; la
        # evidencia de T11 se compara por riesgo, no por ausencia global de
        # plasticidad en el núcleo.
        assert evidence["changed_synapses"] >= 0
        preview = service.preview(backend="C3", task_id="T11", variant=2, plan_mode="risky")
        assert preview["action"]["params"]["detail"] == "low"
        assert len(preview["active_kc"]) == 8
    finally:
        service.close()


def test_thor_evidence_uses_risk_not_raw_valence(tmp_path):
    from estudiante.protocol import Registro
    from estudiante.web_service import BrainService

    service = BrainService(tmp_path)
    try:
        spec, action = service._action("T11", 2, "risky")
        service.get("C3").record(Registro(task_id="T11", action_signature=action, outcome="fail", error_class=spec.error_class, verified_by_retry=True, reward=-1.0))
        evidence = service.thor_evidence("C3")
        preview = service.preview(backend="C3", task_id="T11", variant=2, plan_mode="risky")
        assert evidence["changed_synapses"] > 0
        assert evidence["learned_risks"][1] == preview["risk"]
        assert evidence["learned_mean_risk"] > evidence["neutral_mean_risk"]
    finally:
        service.close()

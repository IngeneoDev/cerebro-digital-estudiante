from __future__ import annotations

from estudiante.tasks import run_task


def test_cr7_has_three_verified_football_variants(tmp_path):
    results = [run_task("T12", variant=variant, workspace=tmp_path) for variant in (1, 2, 3)]
    assert all(result.passed for result in results), [result.exception or result.checks for result in results]
    for result in results:
        assert result.metrics["objects"] >= 25
        assert result.metrics["materials"] >= 10
        assert result.metrics["size"] == [640, 720]
        assert result.metrics["identity_verified"] is False
        assert 0.0 <= result.metrics["reference_palette_similarity"] <= 1.0


def test_cr7_macroscopic_variant_has_verified_detail(tmp_path):
    result = run_task("T12", variant=4, workspace=tmp_path)
    assert result.passed, [result.exception or result.checks]
    assert result.metrics["objects"] >= 120
    assert result.metrics["materials"] >= 20
    assert result.metrics["triangles"] >= 50_000
    assert result.metrics["hair_strands"] >= 15
    assert result.metrics["detail_parts"] >= 25
    assert result.metrics["detail_render_size"] == [900, 900]
    assert result.metrics["identity_verified"] is False


def test_cr7_anatomical_variant_has_fingers_muscles_and_symmetry(tmp_path):
    result = run_task("T12", variant=5, workspace=tmp_path)
    assert result.passed, [result.exception or result.checks]
    assert result.metrics["finger_segments"] >= 24
    assert result.metrics["muscles"] >= 10
    assert result.metrics["symmetry_pairs"] >= 20
    assert result.metrics["symmetry_max_center_error"] < 1e-5
    assert result.metrics["symmetry_max_size_error"] < 1e-5
    assert result.metrics["hands_render_size"] == [900, 700]
    assert result.metrics["identity_verified"] is False


def test_cr7_service_exposes_action_and_artifact_contract(tmp_path):
    from estudiante.web_service import BrainService

    service = BrainService(tmp_path)
    try:
        preview = service.preview(backend="C3", task_id="T12", variant=1, plan_mode="safe")
        assert preview["action"]["tool"] == "blender.cr7"
        assert preview["action"]["params"]["number"] == 7
        assert preview["action"]["params"]["detail"] == "high"
        artifact_dir = service.workspace_dir / "C3" / "T12" / "T12_v1"
        artifact_dir.mkdir(parents=True)
        (artifact_dir / "cr7.png").write_bytes(b"png")
        (artifact_dir / "cr7.blend").write_bytes(b"blend")
        state = service.state("C3")
        assert state["cr7"]["available"] is True
        assert "/T12/T12_v1/cr7.png" in state["cr7"]["image"]
        assert "estilizado" in state["cr7"]["designation"]
    finally:
        service.close()


def test_cr7_refined_variant_has_measured_anatomical_ratios(tmp_path):
    result = run_task("T12", variant=6, workspace=tmp_path)
    assert result.passed, [result.exception or result.checks]
    ratios = result.metrics["anatomical_ratios"]
    assert 0.135 <= ratios["head_height"] <= 0.165
    assert 0.32 <= ratios["shoulder_width"] <= 0.39
    assert 0.72 <= ratios["neck_to_head_width"] <= 0.88
    assert result.metrics["symmetry_pairs"] >= 20

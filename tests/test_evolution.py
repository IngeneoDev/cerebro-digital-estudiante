from __future__ import annotations

import numpy as np
import pytest

from bench.ai_efficiency import benchmark, pareto_front
from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.web_service import BrainService


def test_kc_neurogenesis_is_real_reproducible_and_bounded():
    first = LiteCore(LiteConfig(seed=0))
    second = LiteCore(LiteConfig(seed=0))
    before = first.snapshot()
    result = first.grow(32, seed=73)
    second.grow(32, seed=73)
    assert result == {"old_kc": 2000, "new_kc": 32, "total_kc": 2032}
    assert first.pn_to_kc.shape == (2032, 256)
    assert first.mbon_weights.shape == (16, 2032)
    assert first.snapshot()["n_kc"] == before["n_kc"] + 32
    assert np.array_equal(first.pn_to_kc, second.pn_to_kc)
    pattern = np.random.default_rng(4).uniform(size=256)
    assert np.isfinite(first.valence(pattern))


def test_curriculum_levels_require_verified_curriculum_episodes(tmp_path):
    service = BrainService(tmp_path)
    try:
        assert service.brain_evolution("C3")["curriculum"]["current_level"] == 1
        for index, curriculum_id in enumerate(("L1-3D-MACRO", "L1-RESEARCH", "L1-AI-EFF", "L1-ARCH")):
            taught = service.brain_teach(
                backend="C3", task_id="TEST", tool="test.harness", op="complete_task",
                params={"curriculum_id": curriculum_id}, context_tags=["curriculum", "test"],
                outcome="ok", cause=f"Completó {curriculum_id}", remedy="Evidencia de prueba",
                verified=True, agent="test", model="test", prompt="test", evidence={"test": True},
                external_id=f"curriculum-{curriculum_id}",
            )
            assert taught["added"] is True
        evolution = service.brain_evolution("C3")
        assert evolution["curriculum"]["current_level"] == 2
        assert evolution["questions"]
        assert len(evolution["mutation_proposals"]) == 2
        for curriculum_id in ("L2-ANATOMY", "L2-NEUROGENESIS", "L2-PARETO", "L3-TRANSFER"):
            service.brain_teach(
                backend="C3", task_id="TEST", tool="test.harness", op="complete_task",
                params={"curriculum_id": curriculum_id}, context_tags=["curriculum", "test"],
                outcome="ok", cause=f"Completó {curriculum_id}", remedy="Evidencia de prueba",
                verified=True, agent="test", model="test", prompt="test", evidence={"test": True},
                external_id=f"curriculum-{curriculum_id}",
            )
        assert service.brain_evolution("C3")["curriculum"]["current_level"] == 3
    finally:
        service.close()


def test_architecture_mutation_requires_benchmark_and_survives_reopen(tmp_path):
    service = BrainService(tmp_path)
    try:
        with np.testing.assert_raises(ValueError):
            service.brain_evolve({
                "backend": "C3", "action": "apply_mutation",
                "mutation_id": "mut-kc-neurogenesis-32", "verified": False, "evidence": {},
            })
        benchmark = service.brain_evolve({
            "backend": "C3", "action": "benchmark",
            "mutation_id": "mut-kc-neurogenesis-32",
        })["benchmark"]
        assert benchmark["benchmark_passed"] is True
        with np.testing.assert_raises(ValueError):
            service.brain_evolve({
                "backend": "C3", "action": "apply_mutation",
                "mutation_id": "mut-kc-neurogenesis-32", "verified": True,
                "evidence": {"benchmark_sha256": "a" * 64},
            })
        service.brain_teach(
            backend="C3", task_id="BEFORE_GROWTH", tool="test.harness", op="complete_task",
            params={}, context_tags=["test"], outcome="ok", cause="Aprender antes de crecer",
            remedy="Verificar valencia", verified=True, agent="test", model="test",
            prompt="test", evidence={}, external_id="before-growth",
        )
        with pytest.raises(ValueError, match="obsoleto"):
            service.brain_evolve({
                "backend": "C3", "action": "apply_mutation",
                "mutation_id": "mut-kc-neurogenesis-32", "verified": True,
                "evidence": {"benchmark_sha256": benchmark["benchmark_sha256"]},
            })
        benchmark = service.brain_evolve({
            "backend": "C3", "action": "benchmark",
            "mutation_id": "mut-kc-neurogenesis-32",
        })["benchmark"]
        applied = service.brain_evolve({
            "backend": "C3", "action": "apply_mutation",
            "mutation_id": "mut-kc-neurogenesis-32", "verified": True,
            "evidence": {"benchmark_sha256": benchmark["benchmark_sha256"]},
        })
        assert applied["added"] is True
        assert applied["evolution"]["core"]["n_kc"] == 2032
        assert applied["evolution"]["architecture"]["kc_added"] == 32
        taught = service.brain_teach(
            backend="C3", task_id="AFTER_GROWTH", tool="test.harness", op="complete_task",
            params={}, context_tags=["test"], outcome="ok", cause="Aprender tras crecer",
            remedy="Verificar sinapsis", verified=True, agent="test", model="test",
            prompt="test", evidence={}, external_id="after-growth",
        )
        assert taught["brain"]["total_synapses"] == 16 * 2032
    finally:
        service.close()

    reopened = BrainService(tmp_path)
    try:
        assert reopened.get("C3").backend.core.snapshot()["n_kc"] == 2032
        assert reopened.brain_evolution("C3")["architecture"]["kc_added"] == 32
    finally:
        reopened.close()


def test_ai_efficiency_toy_is_reproducible_and_reports_tradeoffs():
    rows = benchmark(seed=7, lengths=(128, 512), repeats=3)
    assert len(rows) == 8
    assert all(np.isfinite(row.mse) and np.isfinite(row.latency_ms) for row in rows)
    dense = next(row for row in rows if row.algorithm == "dense_attention" and row.sequence_length == 512)
    linear = next(row for row in rows if row.algorithm == "linear_attention" and row.sequence_length == 512)
    sparse = next(row for row in rows if row.algorithm == "sparse_attention_k8" and row.sequence_length == 512)
    assert dense.mse < linear.mse < sparse.mse
    assert dense.activation_memory_elements > linear.activation_memory_elements > sparse.activation_memory_elements
    diagonal = next(row for row in rows if row.algorithm == "diagonal_ssm" and row.sequence_length == 512)
    assert diagonal.projection_parameters == 3 * 32
    assert diagonal.activation_memory_elements == 512 * 32 + 32
    assert set(pareto_front(rows)) == {
        "dense_attention@128", "linear_attention@128", "sparse_attention_k8@128",
        "dense_attention@512", "linear_attention@512", "sparse_attention_k8@512",
    }

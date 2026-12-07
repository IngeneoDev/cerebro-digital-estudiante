"""Benchmark internamente ejecutable para mutaciones del núcleo C3."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from typing import Any

import numpy as np

from estudiante.core_lite import LiteCore
from estudiante.evolution import validate_mutation_evidence


def evidence_hash(evidence: dict[str, Any]) -> str:
    payload = {key: value for key, value in evidence.items() if key != "benchmark_sha256"}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _apply(core: LiteCore, mutation: dict[str, Any]) -> None:
    kind = mutation["kind"]
    params = mutation["params"]
    if kind == "neurogenesis":
        core.grow(int(params["new_kc"]), seed=int(params.get("seed", 73)))
    elif kind == "sparsity":
        core.set_sparsity(int(params["kc_per_pattern"]))
    elif kind != "cortical":
        raise ValueError(f"Mutación no soportada: {kind}")


def run_benchmark(core: LiteCore, mutation: dict[str, Any], *, episode_id: int, seed: int = 7) -> dict[str, Any]:
    """Mide baseline y candidato sobre el estado aprendido, sin aplicar el cambio.

    La cópia candidata recibe la mutación. El núcleo original permanece intacto.
    El hash identifica la evidencia guardada por el servidor; no es una firma
    criptográfica de autenticidad, pero detecta modificaciones posteriores.
    """

    candidate = copy.deepcopy(core)
    _apply(candidate, mutation)
    rng = np.random.default_rng(seed)
    patterns = rng.uniform(0.0, 1.0, size=(48, core.config.n_pn))

    def values(subject: LiteCore) -> np.ndarray:
        return np.asarray([subject.valence(pattern) for pattern in patterns])

    def timed(subject: LiteCore) -> float:
        started = time.perf_counter_ns()
        for pattern in patterns:
            subject.valence(pattern)
        return (time.perf_counter_ns() - started) / 1_000_000.0

    baseline_values = values(core)
    candidate_values = values(candidate)
    timed(core)
    timed(candidate)
    baseline_samples = []
    candidate_samples = []
    for round_index in range(3):
        if round_index % 2:
            candidate_samples.append(timed(candidate))
            baseline_samples.append(timed(core))
        else:
            baseline_samples.append(timed(core))
            candidate_samples.append(timed(candidate))
    baseline_latency = float(np.median(baseline_samples))
    candidate_latency = float(np.median(candidate_samples))
    delta = float(np.mean(np.abs(candidate_values - baseline_values)))
    baseline_snapshot = core.snapshot()
    candidate_snapshot = candidate.snapshot()
    evidence = {
        "schema": "estudiante.c3.mutation_benchmark.v1",
        "seed": seed,
        "episode_id": int(episode_id),
        "mutation_id": mutation["id"],
        "mutation_kind": mutation["kind"],
        "mutation_params": mutation["params"],
        "baseline": {
            "latency_ms": baseline_latency,
            "state_bytes": baseline_snapshot["state_bytes"],
            "n_kc": baseline_snapshot["n_kc"],
        },
        "candidate": {
            "mean_abs_valence_delta": delta,
            "memory_ratio": float(candidate_snapshot["state_bytes"] / baseline_snapshot["state_bytes"]),
            "latency_ratio": float(candidate_latency / baseline_latency) if baseline_latency else 1.0,
            "quality_delta": -delta,
            "latency_ms": candidate_latency,
            "state_bytes": candidate_snapshot["state_bytes"],
            "n_kc": candidate_snapshot["n_kc"],
        },
        "benchmark_passed": True,
        "benchmark_sha256": "pending",
        "provenance": "Ejecutado por BrainService sobre una copia del núcleo aprendido; el original no se modifica.",
    }
    passed, reasons = validate_mutation_evidence(evidence)
    evidence["benchmark_passed"] = passed
    evidence["rejection_reasons"] = reasons
    evidence["benchmark_sha256"] = evidence_hash(evidence)
    return evidence

"""Benchmark reproducible de neurogénesis KC para C3."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from estudiante.core_lite import LiteConfig, LiteCore


def run(seed: int = 7, new_kc: int = 32) -> dict:
    rng = np.random.default_rng(seed)
    patterns = rng.uniform(0.0, 1.0, size=(96, 256))
    core = LiteCore(LiteConfig(seed=0))
    baseline_snapshot = core.snapshot()
    baseline_risks = np.asarray([1.0 - core.valence(pattern) for pattern in patterns])

    def timed() -> float:
        started = time.perf_counter_ns()
        for pattern in patterns:
            core.valence(pattern)
        return (time.perf_counter_ns() - started) / 1_000_000.0

    baseline_latency = float(np.median([timed() for _ in range(5)]))
    growth = core.grow(new_kc, seed=73)
    candidate_risks = np.asarray([1.0 - core.valence(pattern) for pattern in patterns])
    candidate_latency = float(np.median([timed() for _ in range(5)]))
    candidate_snapshot = core.snapshot()
    delta = float(np.mean(np.abs(candidate_risks - baseline_risks)))
    memory_ratio = float(candidate_snapshot["state_bytes"] / baseline_snapshot["state_bytes"])
    latency_ratio = float(candidate_latency / baseline_latency)
    passed = delta <= 0.02 and memory_ratio <= 1.05 and latency_ratio <= 1.25
    return {
        "schema": "estudiante.c3.neurogenesis_benchmark.v1",
        "seed": seed,
        "growth": growth,
        "baseline": {
            "mean_abs_valence_delta": 0.0,
            "memory_ratio": 1.0,
            "latency_ratio": 1.0,
            "quality_delta": 0.0,
            "latency_ms": baseline_latency,
            "state_bytes": baseline_snapshot["state_bytes"],
            "n_kc": baseline_snapshot["n_kc"],
        },
        "candidate": {
            "mean_abs_valence_delta": delta,
            "memory_ratio": memory_ratio,
            "latency_ratio": latency_ratio,
            "quality_delta": 0.0,
            "latency_ms": candidate_latency,
            "state_bytes": candidate_snapshot["state_bytes"],
            "n_kc": candidate_snapshot["n_kc"],
        },
        "benchmark_passed": passed,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results/c3_neurogenesis.json")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--new-kc", type=int, default=32)
    args = parser.parse_args()
    result = run(seed=args.seed, new_kc=args.new_kc)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["benchmark_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    result["file"] = str(path)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

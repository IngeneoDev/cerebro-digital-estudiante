#!/usr/bin/env python3
"""Benchmark A/B C0–C4 con tres semillas (F6)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.scenario import (
    FAILED_ATTEMPT_TOKENS,
    RISK_THRESHOLD,
    SAFE_TOKENS,
    TASKS,
    failure_registro,
    is_repeated_error,
    ordered_specs,
    risky_action,
    safe_action,
    success_registro,
)
from estudiante.api import Estudiante
from estudiante.core_lite import LiteConfig
from estudiante.core_spiking import SpikingConfig, SpikingCore
from estudiante.fb_subcircuit import build_fb_subcircuit
from estudiante.protocol import ActionSignature


CONDITIONS = ("C0", "C1", "C2", "C3", "C4")
SEEDS = (0, 1, 2)
CALIBRATION_REPEATS = 21


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_spiking_core(fb: Any, seed: int) -> SpikingCore:
    return SpikingCore(fb, SpikingConfig(duration_ms=200.0, seed=seed, codegen_target="cython"))


def calibration_patterns() -> tuple[ActionSignature, ActionSignature]:
    a = risky_action(TASKS[0], 1)
    b = ActionSignature("fs.organize", "move", {"ext": "pdf", "year": 2026}, ("sandbox",))
    return a, b


def calibrate_spiking(fb: Any, seed: int) -> tuple[SpikingCore | None, dict[str, Any]]:
    """Repite la secuencia F3 y decide si C4 es evaluable en esta semilla."""

    core = build_spiking_core(fb, seed)
    action_a, action_b = calibration_patterns()
    pattern_a = action_a.feature_vector()
    pattern_b = action_b.feature_vector()

    def sample(pattern: np.ndarray) -> list[float]:
        return [float(core.query(pattern)["mbon_population_hz"]) for _ in range(CALIBRATION_REPEATS)]

    baseline_a = sample(pattern_a)
    baseline_b = sample(pattern_b)
    core.punish(pattern_a, compartment=0)
    punished_a = sample(pattern_a)
    punished_b = sample(pattern_b)
    core.recover(25_000.0)
    recovered_a = sample(pattern_a)

    all_rates = baseline_a + baseline_b + punished_a + punished_b + recovered_a
    mean = lambda values: float(np.mean(values))
    baseline_mean = mean(baseline_a)
    punished_mean = mean(punished_a)
    other_before = mean(baseline_b)
    other_after = mean(punished_b)
    recovered_mean = mean(recovered_a)
    finite = bool(np.isfinite(all_rates).all())
    punishment_reduces = punished_mean < baseline_mean * 0.8
    other_not_exploded = other_after < max(50.0, other_before * 2.0)
    eligible = finite and baseline_mean > 0.0 and punishment_reduces and other_not_exploded
    diagnostic = {
        "condition": "C4",
        "seed": seed,
        "eligible": int(eligible),
        "finite": int(finite),
        "baseline_a_hz": f"{baseline_mean:.9f}",
        "punished_a_hz": f"{punished_mean:.9f}",
        "recovered_a_hz": f"{recovered_mean:.9f}",
        "baseline_b_hz": f"{other_before:.9f}",
        "punished_b_hz": f"{other_after:.9f}",
        "punishment_reduces": int(punishment_reduces),
        "other_not_exploded": int(other_not_exploded),
        "repeats": CALIBRATION_REPEATS,
    }
    if not eligible:
        return None, diagnostic

    core.calibrate([(rate, 0) for rate in baseline_a] + [(rate, 1) for rate in punished_a])
    core.anchor_neutral(baseline_mean)
    return core, diagnostic


def make_estudiante(db_path: Path, condition: str, seed: int, spiking_core: Any | None = None) -> Estudiante:
    lite_config = LiteConfig(seed=seed) if condition == "C3" else None
    return Estudiante(db_path, backend=condition, spiking_core=spiking_core, lite_config=lite_config)


def train(estudiante: Estudiante, condition: str, seed: int) -> list[tuple[ActionSignature, str]]:
    prior_failures: list[tuple[ActionSignature, str]] = []
    for spec in ordered_specs(seed, 1):
        action = risky_action(spec, 1)
        prior_failures.append((action, spec.error_class))
        if condition == "C0":
            continue
        estudiante.record(failure_registro(spec, 1))
        estudiante.record(success_registro(spec, 1))
    return prior_failures


def evaluate_variant(
    estudiante: Estudiante,
    condition: str,
    seed: int,
    variant: int,
    prior_failures: list[tuple[ActionSignature, str]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in ordered_specs(seed, variant):
        action = risky_action(spec, variant)
        started = time.perf_counter()
        response = estudiante.consult(spec.task_id, action)
        consult_ms = (time.perf_counter() - started) * 1000.0
        warned = response.risk >= RISK_THRESHOLD
        repeated = 0
        if warned:
            attempts = 1
            tokens = SAFE_TOKENS
        else:
            attempts = 2
            tokens = SAFE_TOKENS + FAILED_ATTEMPT_TOKENS
            repeated = int(is_repeated_error(action, spec.error_class, prior_failures))
            if condition != "C0":
                estudiante.record(failure_registro(spec, variant))
        if condition != "C0":
            estudiante.record(success_registro(spec, variant))
        rows.append(
            {
                "condition": condition,
                "seed": seed,
                "task_id": spec.task_id,
                "variant": variant,
                "eligible": 1,
                "success": 1,
                "attempts": attempts,
                "repeated_errors": repeated,
                "master_tokens": tokens,
                "consult_ms": f"{consult_ms:.9f}",
                "risk": f"{response.risk:.9f}",
                "confidence": f"{response.confidence:.9f}",
                "warned": int(warned),
                "error_class": spec.error_class,
                "memory_bytes": 0,
            }
        )
    return rows


def run(args: argparse.Namespace) -> list[dict[str, Any]]:
    args.output_dir.mkdir(parents=True, exist_ok=True)
    db_dir = args.output_dir / "f6_db"
    db_dir.mkdir(parents=True, exist_ok=True)
    for old in db_dir.glob("*.sqlite"):
        old.unlink()

    fb = None
    if "C4" in args.conditions:
        completeness = args.data_dir / "2023_03_23_completeness_630_final.csv"
        connectivity = args.data_dir / "2023_03_23_connectivity_630_final.parquet"
        annotations = args.annotations
        for path in (completeness, connectivity, annotations):
            if not path.is_file():
                raise FileNotFoundError(path)
        fb = build_fb_subcircuit(completeness, connectivity, annotations)

    detailed: list[dict[str, Any]] = []
    calibration_rows: list[dict[str, Any]] = []
    for condition in args.conditions:
        for seed in args.seeds:
            spiking_core = None
            eligible = True
            if condition == "C4":
                spiking_core, diagnostic = calibrate_spiking(fb, seed)
                calibration_rows.append(diagnostic)
                eligible = spiking_core is not None
                print(f"C4 seed={seed} eligible={eligible} baseline={diagnostic['baseline_a_hz']} punished={diagnostic['punished_a_hz']}", flush=True)

            db_path = db_dir / f"{condition}_seed{seed}.sqlite"
            if not eligible:
                for variant in (2, 3):
                    for spec in ordered_specs(seed, variant):
                        detailed.append(
                            {
                                "condition": condition,
                                "seed": seed,
                                "task_id": spec.task_id,
                                "variant": variant,
                                "eligible": 0,
                                "success": 0,
                                "attempts": 0,
                                "repeated_errors": 0,
                                "master_tokens": 0,
                                "consult_ms": "0.000000000",
                                "risk": "",
                                "confidence": "",
                                "warned": 0,
                                "error_class": spec.error_class,
                                "memory_bytes": 0,
                            }
                        )
                print(f"{condition} seed={seed} skipped: calibration not reproducible", flush=True)
                continue
            estudiante = make_estudiante(db_path, condition, seed, spiking_core)
            try:
                prior_failures = train(estudiante, condition, seed)
                for variant in (2, 3):
                    detailed.extend(evaluate_variant(estudiante, condition, seed, variant, prior_failures))
            finally:
                estudiante.close()
            memory_bytes = db_path.stat().st_size
            for row in detailed:
                if row["condition"] == condition and row["seed"] == seed and row["eligible"]:
                    row["memory_bytes"] = memory_bytes
            print(f"{condition} seed={seed} done memory_bytes={memory_bytes}", flush=True)

    write_csv(args.output_dir / "f6_runs.csv", detailed)
    write_csv(args.output_dir / "f6_c4_calibration.csv", calibration_rows)
    (args.output_dir / "f6_config.json").write_text(
        json.dumps(
            {
                "conditions": list(args.conditions),
                "seeds": list(args.seeds),
                "risk_threshold": RISK_THRESHOLD,
                "calibration_repeats": CALIBRATION_REPEATS,
                "scenario": "simulated_master_v1",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return detailed


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark A/B del Estudiante")
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--data-dir", type=Path, default=Path("data/shiu_model"))
    parser.add_argument("--annotations", type=Path, default=Path("data/flywire_annotations/supplemental_files/Supplemental_file1_annotations.tsv"))
    parser.add_argument("--conditions", nargs="*", choices=CONDITIONS, default=list(CONDITIONS))
    parser.add_argument("--seeds", nargs="*", type=int, default=list(SEEDS))
    args = parser.parse_args()
    rows = run(args)
    print(f"WROTE {args.output_dir / 'f6_runs.csv'} ({len(rows)} rows)")


if __name__ == "__main__":
    main()

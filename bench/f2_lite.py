#!/usr/bin/env python3
"""Benchmark reproducible del núcleo lite NumPy (F2)."""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.encode import encode_action_signature


RECOVERY_TIMES_MS = [0, 100, 500, 1000, 5000, 25_000]


def make_patterns() -> tuple[np.ndarray, np.ndarray]:
    punished = encode_action_signature(
        "gmail.label",
        "apply_label",
        {"rule": "sender_domain", "bucket": "newsletters"},
        ["inbox", "bulk"],
    )
    other = encode_action_signature(
        "blender.render",
        "render",
        {"engine": "CYCLES", "resolution": 320},
        ["cpu"],
    )
    return punished, other


def measure_query_ms(core: LiteCore, pattern: np.ndarray, repeats: int = 300) -> tuple[float, float]:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        core.valence(pattern)
        samples.append((time.perf_counter() - start) * 1000.0)
    return float(np.mean(samples)), float(np.percentile(samples, 95))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds debe ser >= 1")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    punished_pattern, other_pattern = make_patterns()
    summary_rows: list[dict[str, object]] = []
    recovery_rows: list[dict[str, object]] = []

    for seed in range(args.seeds):
        core = LiteCore(LiteConfig(seed=seed))
        initial_punished = core.valence(punished_pattern)
        initial_other = core.valence(other_pattern)
        overlap = len(set(core.active_kc(punished_pattern)) & set(core.active_kc(other_pattern)))

        start = time.perf_counter()
        punished = core.punish(punished_pattern, compartment=0)
        punish_ms = (time.perf_counter() - start) * 1000.0
        other_after = core.valence(other_pattern)
        query_mean_ms, query_p95_ms = measure_query_ms(core, punished_pattern)

        previous_time = 0
        for recovery_time in RECOVERY_TIMES_MS:
            delta = recovery_time - previous_time
            if delta:
                core.decay(float(delta))
            previous_time = recovery_time
            recovery_rows.append(
                {
                    "seed": seed,
                    "time_ms": recovery_time,
                    "punished_valence": f"{core.valence(punished_pattern):.9f}",
                    "other_valence": f"{core.valence(other_pattern):.9f}",
                }
            )
        recovered = core.valence(punished_pattern)
        snapshot = core.snapshot()
        summary_rows.append(
            {
                "seed": seed,
                "initial_punished_valence": f"{initial_punished:.9f}",
                "initial_other_valence": f"{initial_other:.9f}",
                "punished_valence": f"{punished:.9f}",
                "other_after_punishment": f"{other_after:.9f}",
                "other_valence_delta": f"{other_after - initial_other:.9f}",
                "recovered_valence": f"{recovered:.9f}",
                "kc_overlap": overlap,
                "punish_ms": f"{punish_ms:.9f}",
                "query_mean_ms": f"{query_mean_ms:.9f}",
                "query_p95_ms": f"{query_p95_ms:.9f}",
                "mean_weight_after_recovery": f"{snapshot['mean_weight']:.9f}",
                "min_weight_after_recovery": f"{snapshot['min_weight']:.9f}",
                "max_weight_after_recovery": f"{snapshot['max_weight']:.9f}",
            }
        )

    summary_path = args.output_dir / "f2_lite.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary_rows[0]))
        writer.writeheader()
        writer.writerows(summary_rows)

    recovery_path = args.output_dir / "f2_recovery.csv"
    with recovery_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(recovery_rows[0]))
        writer.writeheader()
        writer.writerows(recovery_rows)

    x = np.asarray(RECOVERY_TIMES_MS, dtype=np.float64)
    punished_curves = np.asarray(
        [[float(row["punished_valence"]) for row in recovery_rows if row["seed"] == seed] for seed in range(args.seeds)]
    )
    other_curves = np.asarray(
        [[float(row["other_valence"]) for row in recovery_rows if row["seed"] == seed] for seed in range(args.seeds)]
    )
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    for curves, label, color in [
        (punished_curves, "Patrón castigado", "#b2182b"),
        (other_curves, "Patrón distinto", "#2166ac"),
    ]:
        mean = curves.mean(axis=0)
        std = curves.std(axis=0)
        ax.plot(x, mean, marker="o", label=label, color=color)
        ax.fill_between(x, mean - std, mean + std, color=color, alpha=0.15)
    ax.axhline(0.5, color="black", linestyle="--", linewidth=1, label="Neutral")
    ax.set_xlabel("Tiempo sin refuerzo (ms)")
    ax.set_ylabel("Valencia")
    ax.set_ylim(0.0, 1.0)
    ax.set_title("F2: depresión por DAN y recuperación lenta del núcleo lite")
    ax.grid(True, alpha=0.25)
    ax.legend()
    fig.tight_layout()
    plot_path = args.output_dir / "f2_lite.png"
    fig.savefig(plot_path, dpi=160)
    plt.close(fig)

    checks = {
        "punishment_negative": all(float(row["punished_valence"]) < 0.35 for row in summary_rows),
        "recovery_neutral": all(abs(float(row["recovered_valence"]) - 0.5) < 0.02 for row in summary_rows),
        "other_not_contaminated": all(abs(float(row["other_valence_delta"])) < 1e-12 for row in summary_rows),
        "disjoint_test_codes": all(int(row["kc_overlap"]) == 0 for row in summary_rows),
    }
    verification_path = args.output_dir / "f2_verification.csv"
    with verification_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["check", "passed"])
        writer.writerows((name, int(passed)) for name, passed in checks.items())
    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")
    print(f"WROTE {summary_path}, {recovery_path}, {plot_path}")
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

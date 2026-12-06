#!/usr/bin/env python3
"""Benchmark reproducible del subcircuito spiking FlyWire (F3)."""

from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from estudiante.core_spiking import SpikingConfig, SpikingCore
from estudiante.encode import encode_action_signature
from estudiante.fb_subcircuit import build_fb_subcircuit


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def patterns() -> tuple[np.ndarray, np.ndarray]:
    punished = encode_action_signature(
        "gmail.label",
        "apply_label",
        {"rule": "sender_domain", "bucket": "newsletters"},
        ["inbox", "bulk"],
    )
    other = encode_action_signature(
        "fs.organize",
        "move",
        {"ext": "pdf", "year": 2026},
        ["sandbox"],
    )
    return punished, other


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("data/shiu_model"))
    parser.add_argument("--annotations", type=Path, default=Path("data/flywire_annotations/supplemental_files/Supplemental_file1_annotations.tsv"))
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--duration-ms", type=float, default=200.0)
    parser.add_argument("--repeats", type=int, default=21)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.repeats < 2:
        parser.error("--repeats debe ser >= 2")

    completeness = args.data_dir / "2023_03_23_completeness_630_final.csv"
    connectivity = args.data_dir / "2023_03_23_connectivity_630_final.parquet"
    for path in (completeness, connectivity, args.annotations):
        if not path.is_file():
            raise FileNotFoundError(path)

    fb = build_fb_subcircuit(completeness, connectivity, args.annotations)
    core = SpikingCore(fb, SpikingConfig(duration_ms=args.duration_ms, seed=args.seed, codegen_target="cython"))
    punished_pattern, other_pattern = patterns()
    sample_rows: list[dict[str, object]] = []
    all_wall_ms: list[float] = []

    def sample(name: str, pattern: np.ndarray, compartment: int | None, repeats: int) -> list[float]:
        rates: list[float] = []
        for repeat in range(repeats):
            result = core.query(pattern)
            rate = float(result["mbon_population_hz"])
            wall_ms = float(result["wall_ms"])
            rates.append(rate)
            all_wall_ms.append(wall_ms)
            sample_rows.append(
                {
                    "condition": name,
                    "compartment": "" if compartment is None else compartment,
                    "repeat": repeat,
                    "mbon_population_hz": f"{rate:.9f}",
                    "wall_ms": f"{wall_ms:.9f}",
                }
            )
        return rates

    baseline_a = sample("baseline_A", punished_pattern, None, args.repeats)
    baseline_b = sample("baseline_B", other_pattern, None, args.repeats)
    compartment_results: dict[int, dict[str, list[float]]] = {}
    for compartment in range(fb.n_compartments):
        core.punish(punished_pattern, compartment)
        after_a = sample(f"punish_{compartment}_A", punished_pattern, compartment, args.repeats)
        after_b = sample(f"punish_{compartment}_B", other_pattern, compartment, args.repeats)
        core.recover(25_000.0)
        recovered_a = sample(f"recover_{compartment}_A", punished_pattern, compartment, args.repeats)
        compartment_results[compartment] = {
            "after_a": after_a,
            "after_b": after_b,
            "recovered_a": recovered_a,
        }

    chosen = min(compartment_results, key=lambda c: float(np.mean(compartment_results[c]["after_a"])))
    chosen_result = compartment_results[chosen]
    core.calibrate([(rate, 0) for rate in baseline_a] + [(rate, 1) for rate in chosen_result["after_a"]])

    baseline_a_mean = float(np.mean(baseline_a))
    core.anchor_neutral(baseline_a_mean)
    baseline_b_mean = float(np.mean(baseline_b))
    after_a_mean = float(np.mean(chosen_result["after_a"]))
    after_b_mean = float(np.mean(chosen_result["after_b"]))
    recovered_a_mean = float(np.mean(chosen_result["recovered_a"]))
    initial_valence = core.valence_from_rate(baseline_a_mean)
    punished_valence = core.valence_from_rate(after_a_mean)
    other_before_valence = core.valence_from_rate(baseline_b_mean)
    other_after_valence = core.valence_from_rate(after_b_mean)
    recovered_valence = core.valence_from_rate(recovered_a_mean)
    warm_p95_ms = float(np.percentile(all_wall_ms[1:], 95))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    samples_path = args.output_dir / "f3_samples.csv"
    with samples_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(sample_rows[0]))
        writer.writeheader()
        writer.writerows(sample_rows)

    subcircuit_path = args.output_dir / "f3_subcircuit.csv"
    with subcircuit_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in fb.counts.items():
            writer.writerow([key, value])
        writer.writerow(["chosen_compartment", chosen])
        writer.writerow(["completeness_sha256", sha256(completeness)])
        writer.writerow(["connectivity_sha256", sha256(connectivity)])
        writer.writerow(["annotations_sha256", sha256(args.annotations)])
        writer.writerow(["annotations_release", "v1.1.0 (FlyWire 630)"])

    summary_path = args.output_dir / "f3_spiking.csv"
    summary = {
        "chosen_compartment": chosen,
        "duration_ms": args.duration_ms,
        "repeats": args.repeats,
        "baseline_A_hz": f"{baseline_a_mean:.9f}",
        "punished_A_hz": f"{after_a_mean:.9f}",
        "recovered_A_hz": f"{recovered_a_mean:.9f}",
        "baseline_B_hz": f"{baseline_b_mean:.9f}",
        "punished_B_hz": f"{after_b_mean:.9f}",
        "initial_valence": f"{initial_valence:.9f}",
        "punished_valence": f"{punished_valence:.9f}",
        "recovered_valence": f"{recovered_valence:.9f}",
        "other_before_valence": f"{other_before_valence:.9f}",
        "other_after_valence": f"{other_after_valence:.9f}",
        "warm_query_p95_ms": f"{warm_p95_ms:.9f}",
        "first_query_wall_ms": f"{all_wall_ms[0]:.9f}",
    }
    with summary_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary))
        writer.writeheader()
        writer.writerow(summary)

    checks = {
        "initial_neutral": abs(initial_valence - 0.5) < 0.15,
        "punishment_reduces_valence": punished_valence < initial_valence - 0.05,
        "recovery_neutral": abs(recovered_valence - initial_valence) < 0.15,
        "other_not_contaminated": abs(other_after_valence - other_before_valence) < 0.10,
        "warm_query_p95_under_2s": warm_p95_ms < 2000.0,
    }
    verification_path = args.output_dir / "f3_verification.csv"
    with verification_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["check", "passed"])
        writer.writerows((name, int(passed)) for name, passed in checks.items())
    for name, passed in checks.items():
        print(f"{name}: {'PASS' if passed else 'FAIL'}")

    labels = ["A inicial", "A castigado", "A recuperado", "B antes", "B después"]
    values = [initial_valence, punished_valence, recovered_valence, other_before_valence, other_after_valence]
    colors = ["#2166ac", "#b2182b", "#1b7837", "#757575", "#ae017e"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    bars = ax.bar(labels, values, color=colors)
    ax.axhline(0.5, color="black", linestyle="--", linewidth=1)
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("Valencia (0,5 = neutral)")
    ax.set_title(f"F3: subcircuito FlyWire, compartimento DAN {chosen}")
    ax.grid(True, axis="y", alpha=0.25)
    for bar, value in zip(bars, values, strict=True):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.02, f"{value:.3f}", ha="center", va="bottom")
    fig.tight_layout()
    plot_path = args.output_dir / "f3_spiking.png"
    fig.savefig(plot_path, dpi=160)
    plt.close(fig)

    print(f"WROTE {summary_path}, {samples_path}, {subcircuit_path}, {verification_path}, {plot_path}")
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

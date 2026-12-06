#!/usr/bin/env python3
"""Análisis y decisión del benchmark F6."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def read_rows(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key in ("seed", "variant", "eligible", "success", "attempts", "repeated_errors", "master_tokens", "warned", "memory_bytes"):
            row[key] = int(row[key])
        for key in ("consult_ms", "risk", "confidence"):
            row[key] = float(row[key]) if row[key] != "" else None
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    eligible = [row for row in rows if row["eligible"]]
    grouped: dict[tuple[str, int, int], list[dict[str, Any]]] = defaultdict(list)
    for row in eligible:
        grouped[(row["condition"], row["variant"], row["seed"])].append(row)
    seed_rows: list[dict[str, Any]] = []
    for (condition, variant, seed), group in sorted(grouped.items()):
        latencies = np.asarray([row["consult_ms"] for row in group], dtype=np.float64)
        seed_rows.append(
            {
                "condition": condition,
                "variant": variant,
                "seed": seed,
                "n_tasks": len(group),
                "success_rate": sum(row["success"] for row in group) / len(group),
                "attempts_mean": sum(row["attempts"] for row in group) / len(group),
                "repeated_errors": sum(row["repeated_errors"] for row in group),
                "repeated_error_rate": sum(row["repeated_errors"] for row in group) / len(group),
                "master_tokens_mean": sum(row["master_tokens"] for row in group) / len(group),
                "consult_mean_ms": float(latencies.mean()),
                "consult_p95_ms": float(np.percentile(latencies, 95)),
                "memory_bytes": max(row["memory_bytes"] for row in group),
            }
        )

    by_condition_variant: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for row in seed_rows:
        by_condition_variant[(row["condition"], row["variant"])].append(row)
    summary: list[dict[str, Any]] = []
    for (condition, variant), group in sorted(by_condition_variant.items()):
        summary.append(
            {
                "condition": condition,
                "variant": variant,
                "n_seeds": len(group),
                "success_rate": float(np.mean([row["success_rate"] for row in group])),
                "attempts_mean": float(np.mean([row["attempts_mean"] for row in group])),
                "repeated_errors": float(np.mean([row["repeated_errors"] for row in group])),
                "repeated_error_rate": float(np.mean([row["repeated_error_rate"] for row in group])),
                "master_tokens_mean": float(np.mean([row["master_tokens_mean"] for row in group])),
                "consult_mean_ms": float(np.mean([row["consult_mean_ms"] for row in group])),
                "consult_p95_ms": float(np.max([row["consult_p95_ms"] for row in group])),
                "memory_bytes": int(np.max([row["memory_bytes"] for row in group])),
            }
        )
    return summary


def decide(rows: list[dict[str, Any]], summary: list[dict[str, Any]]) -> dict[str, Any]:
    eligible = [row for row in rows if row["eligible"]]
    seeds = sorted({row["seed"] for row in eligible})
    summary_index = {(row["condition"], row["variant"]): row for row in summary}

    baseline_totals = {}
    for condition in ("C1", "C2"):
        if all((condition, variant) in summary_index for variant in (2, 3)):
            total = sum(summary_index[(condition, variant)]["repeated_errors"] for variant in (2, 3))
            baseline_totals[condition] = total
    best_baseline = min(baseline_totals, key=baseline_totals.get) if baseline_totals else None

    decisions: dict[str, Any] = {}
    for bio in ("C3", "C4"):
        bio_summary = [summary_index.get((bio, variant)) for variant in (2, 3)]
        if best_baseline is None or any(row is None for row in bio_summary):
            decisions[bio] = {"status": "no evaluable", "reason": "faltan métricas elegibles"}
            continue
        n_seeds = min(row["n_seeds"] for row in bio_summary)
        if n_seeds < 3:
            decisions[bio] = {
                "status": "no evaluable",
                "reason": f"solo {n_seeds}/3 semillas elegibles; C4 no supera la calibración reproducible",
                "n_seeds": n_seeds,
            }
            continue

        reductions = {}
        for variant in (2, 3):
            baseline = summary_index[(best_baseline, variant)]["repeated_errors"]
            value = summary_index[(bio, variant)]["repeated_errors"]
            reductions[variant] = (baseline - value) / baseline if baseline > 0 else (1.0 if value == 0 else 0.0)

        per_seed_pass = {}
        for seed in seeds:
            seed_pass = True
            for variant in (2, 3):
                baseline = sum(
                    row["repeated_errors"]
                    for row in eligible
                    if row["condition"] == best_baseline and row["variant"] == variant and row["seed"] == seed
                )
                value = sum(
                    row["repeated_errors"]
                    for row in eligible
                    if row["condition"] == bio and row["variant"] == variant and row["seed"] == seed
                )
                reduction = (baseline - value) / baseline if baseline > 0 else (1.0 if value == 0 else 0.0)
                seed_pass = seed_pass and reduction >= 0.20
            per_seed_pass[seed] = seed_pass

        p95 = max(row["consult_p95_ms"] for row in bio_summary)
        latency_ok = p95 <= 5000.0
        repeated_ok = all(reductions[variant] >= 0.20 for variant in (2, 3)) and all(per_seed_pass.values())
        tie = all(abs(reductions[variant]) <= 0.05 for variant in (2, 3)) and latency_ok
        if repeated_ok and latency_ok:
            status = "gana"
        elif tie:
            status = "empata"
        else:
            status = "pierde"
        decisions[bio] = {
            "status": status,
            "best_baseline": best_baseline,
            "reductions": reductions,
            "per_seed_pass": per_seed_pass,
            "consult_p95_ms": p95,
            "latency_ok": latency_ok,
            "n_seeds": n_seeds,
        }

    winning = [condition for condition, result in decisions.items() if result["status"] == "gana"]
    tied = [condition for condition, result in decisions.items() if result["status"] == "empata"]
    if winning:
        overall = f"Gana {','.join(winning)}"
    elif tied:
        overall = f"Empata {','.join(tied)}"
    else:
        overall = "El núcleo bio pierde o no es evaluable"
    return {"overall": overall, "best_baseline": best_baseline, "conditions": decisions}


def plot(summary: list[dict[str, Any]], output_dir: Path) -> None:
    conditions = ["C0", "C1", "C2", "C3", "C4"]
    variants = (2, 3)
    colors = ("#2166ac", "#b2182b")
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))
    for ax, metric, title, ylabel in (
        (axes[0], "repeated_errors", "Errores repetidos", "Errores por semilla"),
        (axes[1], "consult_p95_ms", "Latencia de consulta", "p95 (ms)"),
    ):
        x = np.arange(len(conditions))
        width = 0.36
        for index, variant in enumerate(variants):
            values = []
            for condition in conditions:
                match = next((row for row in summary if row["condition"] == condition and row["variant"] == variant), None)
                values.append(np.nan if match is None else match[metric])
            ax.bar(x + (index - 0.5) * width, values, width, label=f"v{variant}", color=colors[index])
        ax.set_xticks(x, conditions)
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.grid(True, axis="y", alpha=0.25)
        ax.legend()
    fig.tight_layout()
    fig.savefig(output_dir / "f6_summary.png", dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analiza f6_runs.csv y aplica la regla de decisión")
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    args = parser.parse_args()
    rows = read_rows(args.output_dir / "f6_runs.csv")
    summary = aggregate(rows)
    write_csv(args.output_dir / "f6_summary.csv", summary)
    decision = decide(rows, summary)
    (args.output_dir / "f6_decision.json").write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
    plot(summary, args.output_dir)
    print(json.dumps(decision, ensure_ascii=False, indent=2))
    print(f"WROTE {args.output_dir / 'f6_summary.csv'}, f6_decision.json, f6_summary.png")


if __name__ == "__main__":
    main()

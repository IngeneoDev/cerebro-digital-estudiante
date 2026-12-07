"""Benchmark CPU reproducible de alternativas a atención densa.

Es un toy de recuperación asociativa, no un benchmark de LLM entrenados ni una
prueba de superioridad universal. Su propósito es enseñar a medir calidad,
latencia, parámetros teóricos de proyección y memoria antes de proponer una
arquitectura. Los algoritmos no se entrenan; no se deben confundir estos
parámetros con los de un LLM completo.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

import numpy as np


@dataclass(frozen=True)
class BenchmarkRow:
    algorithm: str
    sequence_length: int
    dimension: int
    mse: float
    latency_ms: float
    projection_parameters: int
    activation_memory_elements: int
    complexity: str


def softmax(values: np.ndarray) -> np.ndarray:
    shifted = values - values.max(axis=-1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=-1, keepdims=True)


def dense_attention(keys: np.ndarray, values: np.ndarray, query: np.ndarray) -> np.ndarray:
    weights = softmax(keys @ query)
    return weights @ values


def linear_attention(keys: np.ndarray, values: np.ndarray, query: np.ndarray) -> np.ndarray:
    def phi(array: np.ndarray) -> np.ndarray:
        return np.concatenate([np.maximum(array, 0.0), np.maximum(-array, 0.0)], axis=-1)

    kf = phi(keys)
    qf = phi(query)
    kv = kf.T @ values
    denominator = float(qf @ kf.sum(axis=0)) + 1e-8
    return (qf @ kv) / denominator


def sparse_attention(keys: np.ndarray, values: np.ndarray, query: np.ndarray, k: int = 8) -> np.ndarray:
    scores = keys @ query
    indices = np.argpartition(scores, -min(k, scores.size))[-min(k, scores.size):]
    weights = softmax(scores[indices])
    return weights @ values[indices]


def diagonal_ssm(keys: np.ndarray, values: np.ndarray, query: np.ndarray, decay: float = 0.92) -> np.ndarray:
    """Recurrencia diagonal: un estado por canal, sin matriz de estado dxd."""

    dimension = keys.shape[1]
    state = np.zeros(dimension, dtype=np.float64)
    for key, value in zip(keys, values):
        state = decay * state + key * value
    output = query * state
    return output / (float(np.linalg.norm(output)) + 1e-8)


def make_case(seed: int, length: int, dimension: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    keys = rng.normal(size=(length, dimension))
    values = rng.normal(size=(length, dimension))
    query = rng.normal(size=dimension)
    keys /= np.linalg.norm(keys, axis=1, keepdims=True)
    query /= np.linalg.norm(query)
    target = dense_attention(keys, values, query)
    return keys, values, query, target


def benchmark(*, seed: int = 7, lengths: tuple[int, ...] = (128, 256, 512, 1024, 2048), dimension: int = 32, repeats: int = 9) -> list[BenchmarkRow]:
    algorithms: list[tuple[str, Callable, int, str]] = [
        ("dense_attention", dense_attention, 4 * dimension * dimension, "O(T^2 d)"),
        ("linear_attention", linear_attention, 4 * dimension * dimension, "O(T d^2)"),
        ("sparse_attention_k8", sparse_attention, 4 * dimension * dimension, "O(T d + T k)"),
        ("diagonal_ssm", diagonal_ssm, 3 * dimension, "O(T d)"),
    ]
    rows: list[BenchmarkRow] = []
    for length in lengths:
        keys, values, query, target = make_case(seed, length, dimension)
        for name, function, parameters, complexity in algorithms:
            output = function(keys, values, query)
            mse = float(np.mean((output - target) ** 2))
            samples = []
            for _ in range(repeats):
                started = time.perf_counter_ns()
                function(keys, values, query)
                samples.append((time.perf_counter_ns() - started) / 1_000_000.0)
            latency = float(np.median(samples))
            if name == "dense_attention":
                memory = length * length
            elif name == "sparse_attention_k8":
                memory = length * min(8, length)
            elif name == "diagonal_ssm":
                memory = length * dimension + dimension
            else:
                memory = length * dimension
            rows.append(BenchmarkRow(name, length, dimension, mse, latency, parameters, memory, complexity))
    return rows


def pareto_front(rows: list[BenchmarkRow]) -> list[str]:
    selected: list[str] = []
    for row in rows:
        peers = [other for other in rows if other.sequence_length == row.sequence_length]
        dominated = any(
            other.algorithm != row.algorithm and other.mse <= row.mse and other.latency_ms <= row.latency_ms and other.activation_memory_elements <= row.activation_memory_elements
            and (other.mse < row.mse or other.latency_ms < row.latency_ms or other.activation_memory_elements < row.activation_memory_elements)
            for other in peers
        )
        if not dominated:
            selected.append(f"{row.algorithm}@{row.sequence_length}")
    return selected


def write_outputs(rows: list[BenchmarkRow], output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "estudiante.ai_efficiency.v1",
        "scope": "Toy CPU de recuperación asociativa; no compara LLM entrenados ni prueba superioridad universal. projection_parameters es una cuenta teórica de proyecciones, no parámetros entrenados.",
        "seed": 7,
        "rows": [asdict(row) for row in rows],
        "pareto_front": pareto_front(rows),
    }
    json_path = output_dir / "ai_efficiency.json"
    csv_path = output_dir / "ai_efficiency.csv"
    md_path = output_dir / "ai_efficiency.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(rows[0]).keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)
    lines = [
        "# Benchmark CPU de eficiencia IA", "",
        "Alcance: toy de recuperación asociativa. No es una comparación de LLM entrenados.", "",
        "| Algoritmo | T | MSE | ms | Parámetros de proyección | Memoria activación | Complejidad |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(f"| {row.algorithm} | {row.sequence_length} | {row.mse:.6f} | {row.latency_ms:.4f} | {row.projection_parameters} | {row.activation_memory_elements} | {row.complexity} |")
    lines.extend(["", "Frontera de Pareto: " + ", ".join(payload["pareto_front"]), ""])
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": md_path}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results/ai_efficiency")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    rows = benchmark(seed=args.seed)
    paths = write_outputs(rows, Path(args.output))
    print(json.dumps({"rows": len(rows), "pareto_front": pareto_front(rows), "files": {key: str(value) for key, value in paths.items()}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

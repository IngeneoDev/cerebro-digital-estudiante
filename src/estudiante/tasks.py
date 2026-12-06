"""Descubrimiento y ejecución de las tareas T01–T12 y sus variantes."""

from __future__ import annotations

import importlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from estudiante.memory import Memory


@dataclass
class TaskRun:
    task_id: str
    variant: int
    backend: str
    passed: bool
    elapsed_ms: float
    checks: dict[str, bool]
    metrics: dict[str, Any]
    human_sample_required: bool
    notes: str
    exception: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def task_root() -> Path:
    return Path(__file__).resolve().parents[2] / "tasks"


def load_variants(task_id: str) -> list[dict[str, Any]]:
    path = task_root() / task_id / "variants.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data["variants"]


def run_task(
    task_id: str,
    *,
    variant: int = 1,
    workspace: str | Path = "results/tasks",
    urls: list[str] | None = None,
    instruction: str = "",
    allow_private: bool = False,
) -> TaskRun:
    task_module = importlib.import_module(f"tasks.{task_id}.task")
    verifier_module = importlib.import_module(f"tasks.{task_id}.verifier")
    classes = [value for name, value in vars(task_module).items() if isinstance(value, type) and getattr(value, "task_id", None) == task_id]
    if len(classes) != 1:
        raise RuntimeError(f"No se encontró una única implementación para {task_id}")
    task_kwargs: dict[str, Any] = {}
    if task_id == "T13":
        task_kwargs = {"urls": urls, "instruction": instruction, "allow_private": allow_private}
    task = classes[0](workspace=Path(workspace) / f"{task_id}_v{variant}", variant=variant, **task_kwargs)
    started = time.perf_counter()
    exception = None
    try:
        raw = task.run()
        raw.setdefault("variant", variant)
        verification = verifier_module.verify(raw)
        passed = verification.passed
        checks = verification.checks
        metrics = verification.metrics
        human_sample = verification.human_sample_required
        notes = verification.notes
    except Exception as exc:
        exception = f"{type(exc).__name__}: {exc}"
        passed, checks, metrics, human_sample, notes = False, {}, {}, False, "Excepción durante la ejecución"
    elapsed = (time.perf_counter() - started) * 1000.0
    return TaskRun(task_id, variant, "", passed, elapsed, checks, metrics, human_sample, notes, exception)


def run_suite(*, task_ids: list[str] | None = None, variants: list[int] | None = None, output_dir: str | Path = "results/f5") -> list[TaskRun]:
    ids = task_ids or [f"T{index:02d}" for index in range(1, 11)]
    selected_variants = variants or [1, 2, 3]
    results: list[TaskRun] = []
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    memory = Memory(output / "benchmark.sqlite")
    run_id = f"F5-{time.time_ns()}"
    for task_id in ids:
        for variant in selected_variants:
            result = run_task(task_id, variant=variant)
            result.backend = "environment"
            results.append(result)
    (output / "runs.json").write_text(json.dumps([row.to_dict() for row in results], ensure_ascii=False, indent=2), encoding="utf-8")
    columns = ["task_id", "variant", "backend", "passed", "elapsed_ms", "human_sample_required", "exception"]
    lines = [",".join(columns)]
    for row in results:
        values = []
        for column in columns:
            value = getattr(row, column)
            text = str(value).replace('"', '""')
            values.append(f'"{text}"')
        lines.append(",".join(values))
    (output / "runs.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    passed = sum(row.passed for row in results)
    for index, row in enumerate(results):
        memory.add_run(
            run_id=f"{run_id}-{index:03d}",
            condition="F5",
            task_id=row.task_id,
            seed=row.variant,
            success=int(row.passed),
            attempts=1,
            repeated_errors=int(bool(row.exception)),
            master_tokens=0,
            consult_ms=row.elapsed_ms,
        )
    memory.close()
    return results

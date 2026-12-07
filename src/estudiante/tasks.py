"""Descubrimiento y ejecución de las tareas T01–T13 y sus variantes."""

from __future__ import annotations

import importlib
import json
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

from estudiante.errors import classify_exception
from estudiante.memory import Memory
from estudiante.trace import bind_step_callback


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
    error_class: str = ""
    error_detail: str = ""
    artifacts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def task_root() -> Path:
    return Path(__file__).resolve().parents[2] / "tasks"


def load_variants(task_id: str) -> list[dict[str, Any]]:
    path = task_root() / task_id / "variants.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data["variants"]


def _artifact_candidates(raw: dict[str, Any], directory: Path) -> list[Path]:
    candidates: list[Path] = []
    for key in ("output", "detail_output", "metadata", "evidence", "blend", "screenshot"):
        value = raw.get(key)
        if not value:
            continue
        path = Path(str(value))
        if path.is_file():
            candidates.append(path)
    for path in sorted(directory.glob("*.json")):
        if path not in candidates:
            candidates.append(path)
    for path in sorted(directory.glob("*.png")):
        if path not in candidates:
            candidates.append(path)
    return candidates


def _write_summary(task_id: str, raw: dict[str, Any], directory: Path) -> Path:
    """Crea un entregable breve sin copiar cuerpos de correo a la memoria."""

    if task_id == "T01":
        plan = raw.get("plan", [])
        labels = Counter(str(row.get("label", "")) for row in plan)
        summary = {
            "task_id": task_id,
            "kind": "gmail_simulated_summary",
            "messages_processed": len(raw.get("messages", [])),
            "planned_actions": len(plan),
            "labels": dict(sorted(labels.items())),
            "deleted_ids": len(raw.get("deleted_ids", [])),
            "moved_ids": len(raw.get("moved_ids", [])),
            "note": "Gmail simulado. No se guardan cuerpos de correo; solo el resumen verificable del plan.",
        }
    elif task_id == "T08":
        summary = {
            "task_id": task_id,
            "kind": "filesystem_tree",
            "root": raw.get("root"),
            "tree": raw.get("tree", []),
        }
    else:
        summary = {
            "task_id": task_id,
            "kind": "task_summary",
            "variant": raw.get("variant"),
            "keys": sorted(raw),
        }
    path = directory / "summary.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_task(
    task_id: str,
    *,
    variant: int = 1,
    workspace: str | Path = "results/tasks",
    urls: list[str] | None = None,
    instruction: str = "",
    allow_private: bool = False,
    step_callback: Callable[..., None] | None = None,
) -> TaskRun:
    directory = Path(workspace) / f"{task_id}_v{variant}"
    directory.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    exception: str | None = None
    error_class = ""
    error_detail = ""
    checks: dict[str, bool] = {}
    metrics: dict[str, Any] = {}
    human_sample = False
    notes = ""
    raw: dict[str, Any] = {}
    task_completed = False

    def step(stage: str, status: str, title: str, **kwargs: Any) -> None:
        if step_callback is None:
            return
        payload = dict(kwargs)
        payload.setdefault("started", started)
        step_callback(stage=stage, status=status, title=title, **payload)

    with bind_step_callback(step_callback):
        try:
            step("task", "running", f"Preparando {task_id} v{variant}", detail="Cargando implementación y verificador.")
            project_root = str(task_root().parent)
            if project_root not in sys.path:
                sys.path.insert(0, project_root)
            task_module = importlib.import_module(f"tasks.{task_id}.task")
            verifier_module = importlib.import_module(f"tasks.{task_id}.verifier")
            classes = [
                value
                for value in vars(task_module).values()
                if isinstance(value, type) and getattr(value, "task_id", None) == task_id
            ]
            if len(classes) != 1:
                raise RuntimeError(f"No se encontró una única implementación para {task_id}")
            task_kwargs: dict[str, Any] = {}
            if task_id == "T13":
                task_kwargs = {"urls": urls, "instruction": instruction, "allow_private": allow_private}
            task = classes[0](workspace=directory, variant=variant, **task_kwargs)
            step("task", "running", f"Ejecutando {task_id}", detail=instruction[:500] or "Ejecución determinista del entorno.")
            raw = task.run()
            task_completed = True
            raw.setdefault("variant", variant)
            step("task", "ok", f"{task_id} produjo su salida", detail="La herramienta terminó; ahora compruebo el resultado.")
            step("verification", "running", "Verificando el resultado", detail="Comprobaciones automáticas del entorno.")
            verification = verifier_module.verify(raw)
            passed = verification.passed
            checks = verification.checks
            metrics = verification.metrics
            human_sample = verification.human_sample_required
            notes = verification.notes
            failed_checks = [name for name, ok in checks.items() if not ok]
            if passed:
                step("verification", "ok", "Verificación aprobada", detail=f"{len(checks)} comprobaciones superadas.", metadata={"checks": checks})
            else:
                error_class = "verification_failed"
                error_detail = "[REAL] El verificador detectó: " + ", ".join(failed_checks)
                step(
                    "verification",
                    "error",
                    "Verificación rechazada",
                    detail=error_detail,
                    metadata={"failed_checks": failed_checks, "checks": checks},
                )
        except Exception as exc:
            info = classify_exception(exc)
            exception = f"{type(exc).__name__}: {exc}"
            error_class = info.error_class
            error_detail = info.detail[:240]
            passed = False
            checks = {"task_completed": False}
            metrics = {}
            human_sample = False
            notes = info.remedy
            step(
                "task",
                "error",
                f"Falló {task_id}",
                detail=f"{error_class}: {error_detail}",
                source="entorno",
                metadata=info.metadata,
            )

    artifacts = _artifact_candidates(raw, directory) if task_completed else []
    if task_id in {"T01", "T08"}:
        summary = _write_summary(task_id, raw, directory)
        artifacts = [summary] + [path for path in artifacts if path != summary]
    elif not artifacts:
        artifacts.append(_write_summary(task_id, raw, directory))
    elapsed = (time.perf_counter() - started) * 1000.0
    if step_callback is not None:
        step_callback(
            stage="artifact",
            status="ok" if artifacts else "error",
            title="Entregable preparado" if artifacts else "Sin entregable",
            detail=", ".join(path.name for path in artifacts),
            source="entorno",
            metadata={"artifacts": [str(path) for path in artifacts]},
            started=started,
        )
    return TaskRun(
        task_id,
        variant,
        "",
        passed,
        elapsed,
        checks,
        metrics,
        human_sample,
        notes,
        exception,
        error_class,
        error_detail,
        [str(path) for path in artifacts],
    )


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

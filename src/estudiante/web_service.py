"""Servicio de la consola docente web del Estudiante."""

from __future__ import annotations

import copy
import json
import platform
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from estudiante.api import Estudiante
from estudiante.browser_research import normalize_urls, research_query, validate_public_url
from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.cortical_hypothesis import observe as observe_cortical
from estudiante.errors import OperationalError, classify_exception
from estudiante.evolution import architecture_summary, curriculum_view, mutation_candidates, question_candidates, validate_mutation_evidence
from estudiante.master_llm import MasterNotConfigured, execute_master, load_config, save_config
from estudiante.memory import Episode
from estudiante.protocol import ActionSignature
from estudiante.tasks import run_task as run_environment_task

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bench.c3_mutations import evidence_hash, run_benchmark as run_core_benchmark
from bench.scenario import TaskSpec


WEB_BACKENDS = ("C0", "C1", "C2", "C3")

THOR_TASK = {
    "task_id": "T11",
    "tool": "blender.thor",
    "op": "build_clone",
    "risky_params": {"style": "stylized", "cape": "red", "detail": "low"},
    "context_tags": ("blender", "headless", "clone3d"),
    "error_class": "scene_error",
}

CR7_TASK = {
    "task_id": "T12",
    "tool": "blender.cr7",
    "op": "build_footballer",
    "risky_params": {"subject": "cr7_stylized", "kit": "portugal", "number": 7, "detail": "low"},
    "context_tags": ("blender", "headless", "clone3d", "football"),
    "error_class": "scene_error",
}


class BrainService:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.db_dir = self.root / "db"
        self.workspace_dir = self.root / "workspaces"
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self._clients: dict[str, Estudiante] = {}
        self._lock = threading.RLock()
        self._run_lock = threading.Lock()
        self._master_lock = threading.Lock()
        self._jobs_lock = threading.RLock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def close(self) -> None:
        with self._lock:
            for client in self._clients.values():
                client.close()
            self._clients.clear()

    def _db_path(self, backend: str) -> Path:
        return self.db_dir / f"{backend.lower()}.sqlite"

    def _record_step(
        self,
        *,
        run_id: str,
        backend: str,
        task_id: str,
        stage: str,
        status: str,
        title: str,
        detail: str = "",
        source: str = "sistema",
        metadata: dict[str, Any] | None = None,
        started: float | None = None,
    ) -> dict[str, Any]:
        elapsed = (time.perf_counter() - started) * 1000.0 if started is not None else 0.0
        step = self.get(backend).memory.add_learning_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage=stage,
            status=status,
            title=title,
            detail=detail,
            source=source,
            elapsed_ms=elapsed,
            metadata=metadata,
        )
        with self._jobs_lock:
            job = self._jobs.get(run_id)
            if job is not None and job.get("status") == "running":
                job["progress"] = max(int(job.get("progress", 0)), min(95, step.sequence * 4))
                job["updated_ts"] = time.time()
        return step.to_dict()

    def _step_callback(self, *, run_id: str, backend: str, task_id: str):
        def callback(**kwargs: Any) -> None:
            self._record_step(run_id=run_id, backend=backend, task_id=task_id, **kwargs)

        return callback

    def _diagnostic_command(self, *, run_id: str, backend: str, task_id: str, command: list[str], timeout: int = 20) -> tuple[bool, str]:
        started = time.perf_counter()
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="command",
            status="running",
            title="Comprobando ejecutable",
            detail=" ".join(command),
            source="diagnóstico",
            metadata={"command": command},
            started=started,
        )
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except Exception as error:
            info = classify_exception(error)
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="command",
                status="error",
                title="El comando de diagnóstico falló",
                detail=info.detail,
                source="diagnóstico",
                metadata=info.metadata,
                started=started,
            )
            return False, info.detail
        output = (result.stdout or result.stderr or "").strip()
        ok = result.returncode == 0
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="command",
            status="ok" if ok else "error",
            title="Ejecutable comprobado" if ok else "El ejecutable respondió con error",
            detail=output[-1000:] or f"returncode={result.returncode}",
            source="diagnóstico",
            metadata={"returncode": result.returncode},
            started=started,
        )
        return ok, output[-1000:]

    def _runtime_diagnostics(
        self,
        *,
        run_id: str,
        backend: str,
        task_id: str,
        urls: list[str] | None,
        instruction: str,
        variant: int,
        allow_private: bool,
    ) -> tuple[list[str] | None, dict[str, Any], OperationalErrorInfo | None]:
        from estudiante.errors import OperationalErrorInfo

        started = time.perf_counter()
        runtime: dict[str, Any] = {
            "python": platform.python_version(),
            "platform": platform.system().lower(),
            "blender": False,
            "playwright": False,
            "chromium": False,
        }
        research_urls: list[str] | None = None
        first_error: OperationalErrorInfo | None = None
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="preflight",
            status="running",
            title="Comprobando el entorno real",
            detail=f"Python {runtime['python']} · {runtime['platform']}.",
            source="diagnóstico",
            metadata=runtime,
            started=started,
        )
        if task_id in {"T04", "T05", "T06", "T07", "T11", "T12"}:
            executable = shutil.which("blender")
            runtime["blender"] = bool(executable)
            runtime["blender_path"] = executable
            if executable:
                ok, output = self._diagnostic_command(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    command=[executable, "--version"],
                )
                runtime["blender_version"] = output.splitlines()[0] if output else "unknown"
                if not ok:
                    first_error = classify_exception(output or "Blender --version falló")
            else:
                first_error = OperationalErrorInfo(
                    "blender_not_installed",
                    "[REAL] Blender no está instalado o no está en el PATH.",
                    "Instalar Blender o añadirlo al PATH antes de ejecutar tareas 3D.",
                    {"dependency": "blender"},
                )
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="dependency",
                    status="error",
                    title="Falta Blender",
                    detail=first_error.detail,
                    source="diagnóstico",
                    metadata=first_error.metadata,
                    started=started,
                )
        if task_id == "T13":
            try:
                research_urls = normalize_urls(urls, instruction, limit=variant)
                for url in research_urls:
                    validated = validate_public_url(url, allow_private=allow_private)
                    self._record_step(
                        run_id=run_id,
                        backend=backend,
                        task_id=task_id,
                        stage="url",
                        status="ok",
                        title="URL pública validada",
                        detail=validated,
                        source="política URL",
                        started=started,
                    )
            except Exception as error:
                info = classify_exception(error)
                first_error = first_error or info
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="url",
                    status="error",
                    title="La URL no superó la validación",
                    detail=info.detail,
                    source="política URL",
                    metadata=info.metadata,
                    started=started,
                )
            try:
                from playwright.sync_api import sync_playwright

                runtime["playwright"] = True
                with sync_playwright() as playwright:
                    executable = playwright.chromium.executable_path
                    runtime["chromium_path"] = executable
                    runtime["chromium"] = Path(executable).is_file()
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="dependency",
                    status="ok" if runtime["chromium"] else "error",
                    title="Playwright y Chromium comprobados" if runtime["chromium"] else "Falta el ejecutable de Chromium",
                    detail=str(runtime.get("chromium_path", "")),
                    source="Playwright",
                    metadata={"playwright": True, "chromium": runtime["chromium"]},
                    started=started,
                )
                if not runtime["chromium"]:
                    first_error = first_error or OperationalErrorInfo(
                        "chromium_not_installed",
                        "[REAL] Chromium de Playwright no existe en la ruta esperada.",
                        "Ejecutar playwright install chromium y revisar PLAYWRIGHT_BROWSERS_PATH.",
                        {"dependency": "chromium"},
                    )
            except Exception as error:
                info = classify_exception(error)
                runtime["playwright"] = "playwright" not in info.error_class
                first_error = first_error or info
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="dependency",
                    status="error",
                    title="Fallo al comprobar Playwright/Chromium",
                    detail=info.detail,
                    source="Playwright",
                    metadata=info.metadata,
                    started=started,
                )
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="preflight",
            status="warning" if first_error else "ok",
            title="Entorno listo" if not first_error else "Entorno no listo; registraré el fallo",
            detail=first_error.detail if first_error else "Dependencias disponibles.",
            source="diagnóstico",
            metadata=runtime,
            started=started,
        )
        return research_urls, runtime, first_error

    def _artifact_payload(self, backend: str, paths: list[str]) -> list[dict[str, Any]]:
        artifacts: list[dict[str, Any]] = []
        for raw_path in paths:
            path = Path(raw_path)
            try:
                relative = path.resolve().relative_to(self.workspace_dir.resolve())
            except ValueError:
                continue
            if not path.is_file():
                continue
            artifacts.append(
                {
                    "name": path.name,
                    "url": f"/artifacts/{relative.as_posix()}",
                    "size": path.stat().st_size,
                    "kind": path.suffix.lower().lstrip(".") or "file",
                }
            )
        return artifacts

    def _public_jobs(self) -> list[dict[str, Any]]:
        with self._jobs_lock:
            jobs = sorted(self._jobs.values(), key=lambda job: job["created_ts"], reverse=True)[:10]
            return [
                {key: value for key, value in job.items() if key not in {"event", "error"}}
                for job in jobs
            ]

    @staticmethod
    def _validate_run_args(backend: str, task_id: str, variant: int, plan_mode: str) -> None:
        if backend.upper() not in WEB_BACKENDS:
            raise ValueError("Backend no disponible")
        allowed = (1, 2, 3, 4) if task_id == "T12" else (1, 2, 3)
        if variant not in allowed:
            raise ValueError(f"La variante debe ser una de {allowed}")
        if plan_mode not in ("safe", "risky"):
            raise ValueError("El plan debe ser safe o risky")

    def start_run(self, **payload: Any) -> dict[str, Any]:
        backend = str(payload.get("backend", "C3")).upper()
        task_id = str(payload.get("task_id", "T01"))
        variant = int(payload.get("variant", 1))
        plan_mode = str(payload.get("plan_mode", "safe"))
        self._validate_run_args(backend, task_id, variant, plan_mode)
        run_id = f"web-{time.time_ns()}"
        job = {
            "id": run_id,
            "backend": backend,
            "task_id": task_id,
            "variant": variant,
            "plan_mode": plan_mode,
            "status": "queued",
            "created_ts": time.time(),
            "updated_ts": time.time(),
            "progress": 0,
        }
        payload = {key: value for key, value in payload.items() if key != "run_id"}
        with self._jobs_lock:
            self._jobs[run_id] = job
        thread = threading.Thread(target=self._run_job, args=(run_id, payload), daemon=True)
        thread.start()
        return {"job": dict(job), "state": self.state(backend)}

    def _run_job(self, run_id: str, payload: dict[str, Any]) -> None:
        with self._jobs_lock:
            job = self._jobs[run_id]
            job["status"] = "running"
            job["updated_ts"] = time.time()
        try:
            result = self.run(**payload, run_id=run_id)
            with self._jobs_lock:
                job.update(
                    status="completed",
                    updated_ts=time.time(),
                    progress=100,
                    event=result["event"],
                )
        except Exception as error:
            with self._jobs_lock:
                job.update(
                    status="error",
                    updated_ts=time.time(),
                    progress=100,
                    error=f"{type(error).__name__}: {error}",
                )

    def job_status(self, run_id: str) -> dict[str, Any]:
        with self._jobs_lock:
            job = self._jobs.get(run_id)
            if job is None:
                raise ValueError("Trabajo no encontrado")
            result = dict(job)
        if result.get("status") == "completed" and result.get("event"):
            result["state"] = self.state(result["backend"])
        return result

    def submit_to_master(self, *, prompt: str, backend: str, task_id: str, variant: int = 1, plan_mode: str = "safe") -> dict[str, Any]:
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("Escribe un prompt antes de enviarlo al maestro")
        if backend.upper() not in WEB_BACKENDS:
            raise ValueError("Backend no disponible")
        allowed = (1, 2, 3, 4) if task_id == "T12" else (1, 2, 3)
        if variant not in allowed or plan_mode not in ("safe", "risky"):
            raise ValueError("Variante o plan no válido")
        item = {
            "id": f"master-{time.time_ns()}",
            "ts": time.time(),
            "status": "pending",
            "prompt": prompt,
            "backend": backend.upper(),
            "task_id": task_id,
            "variant": variant,
            "plan_mode": plan_mode,
            "channel": "arena_chat_next_turn",
            "notice": "El servidor no puede escribir automáticamente en el chat. El maestro de este chat procesará la bandeja en su siguiente turno.",
        }
        directory = self.root / "maestro"
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / "outbox.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        (directory / "latest.json").write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
        return item

    def master_outbox(self) -> list[dict[str, Any]]:
        path = self.root / "maestro" / "outbox.jsonl"
        if not path.is_file():
            return []
        items = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return list(reversed(items))

    def update_master_item(self, item_id: str, status: str, note: str = "") -> dict[str, Any]:
        if status not in ("pending", "processing", "completed", "cancelled"):
            raise ValueError("Estado de la bandeja no válido")
        items = self.master_outbox()
        selected = next((item for item in items if item["id"] == item_id), None)
        if selected is None:
            raise ValueError("Prompt no encontrado en la bandeja")
        selected["status"] = status
        selected["note"] = note
        selected["updated_ts"] = time.time()
        path = self.root / "maestro" / "outbox.jsonl"
        path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in reversed(items)), encoding="utf-8")
        return selected

    @staticmethod
    def _apply_core_mutation(client: Estudiante, mutation: dict[str, Any]) -> None:
        kind = mutation["kind"]
        params = mutation["params"]
        if kind == "neurogenesis":
            client.backend.grow(int(params["new_kc"]), seed=int(params.get("seed", 73)))
        elif kind == "sparsity":
            client.backend.set_sparsity(int(params["kc_per_pattern"]))
        elif kind == "cortical":
            return
        else:
            raise ValueError(f"Mutación no soportada: {kind}")

    def get(self, backend: str) -> Estudiante:
        backend = backend.upper()
        if backend not in WEB_BACKENDS:
            raise ValueError("Backend no disponible en la consola; C4 queda como experimento inestable")
        with self._lock:
            if backend in self._clients:
                return self._clients[backend]
            client = Estudiante(
                self._db_path(backend),
                backend=backend,
                lite_config=LiteConfig(seed=0) if backend == "C3" else None,
            )
            if backend == "C3":
                episodes = list(reversed(client.memory.list_episodes(limit=100_000)))
                pending = [
                    item for item in client.memory.list_mutations(backend)
                    if item["status"] == "applied"
                ]
                pending.sort(key=lambda item: (int(item.get("after_episode_id") or 0), item.get("applied_at") or "", item["id"]))
                for episode in episodes:
                    while pending and int(pending[0].get("after_episode_id") or 0) < episode.id:
                        self._apply_core_mutation(client, pending.pop(0))
                    if episode.verified:
                        client.backend.record(episode)
                for mutation in pending:
                    self._apply_core_mutation(client, mutation)
                latest = client.memory.latest_neuromod()
                if latest:
                    client.neuromod.da = latest["da"]
                    client.neuromod.ht5 = latest["ht5"]
                    client.neuromod.ne = latest["ne"]
                    client.neuromod.ach = latest["ach"]
            self._clients[backend] = client
            return client

    @staticmethod
    def _episode_dict(episode: Episode) -> dict[str, Any]:
        return {
            "id": episode.id,
            "task_id": episode.task_id,
            "ts": episode.ts,
            "outcome": episode.outcome,
            "error_class": episode.error_class,
            "error_detail": episode.error_detail,
            "cause_hypothesis": episode.cause_hypothesis,
            "verified": episode.verified,
            "reward": episode.reward,
            "master_tokens": episode.master_tokens,
            "action": episode.action_signature.to_dict(),
        }

    @staticmethod
    def _cosine(left: np.ndarray, right: np.ndarray) -> float:
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        return float(np.dot(left, right) / denominator) if denominator else 0.0

    def _metrics(self, client: Estudiante) -> dict[str, Any]:
        episodes = list(reversed(client.memory.list_episodes(limit=100_000)))
        lessons = client.memory.list_lessons()
        runs = client.memory.list_runs()
        prior_failures: list[tuple[ActionSignature, str]] = []
        repeated = 0
        simulated_failures = 0
        real_failures = 0
        for episode in episodes:
            if episode.failed:
                vector = episode.features
                if any(
                    prior_error == episode.error_class
                    and self._cosine(vector, prior_action.feature_vector()) >= 0.65
                    for prior_action, prior_error in prior_failures
                ):
                    repeated += 1
                prior_failures.append((episode.action_signature, episode.error_class))
                if episode.error_detail.startswith("[SIMULADO]"):
                    simulated_failures += 1
                else:
                    real_failures += 1
        successes = sum(episode.outcome == "ok" for episode in episodes)
        failures = sum(episode.failed for episode in episodes)
        operational_classes = {
            "playwright_not_installed",
            "chromium_not_installed",
            "blender_not_installed",
            "command_not_found",
            "command_timeout",
            "command_permission_denied",
            "blender_command_failed",
            "dns_resolution_failed",
            "browser_timeout",
            "url_policy_rejected",
            "invalid_tool_output",
            "package_not_found",
            "missing_system_package",
        }
        operational_errors = sum(episode.error_class in operational_classes for episode in episodes)
        verified_lessons = sum(lesson.status == "verificada" for lesson in lessons)
        hypotheses = sum(lesson.status == "hipotesis" for lesson in lessons)
        latencies = np.asarray([run.consult_ms for run in runs], dtype=np.float64)
        repeated_rate = repeated / failures if failures else 0.0
        return {
            "episodes": len(episodes),
            "successes": successes,
            "failures": failures,
            "success_rate": successes / len(episodes) if episodes else 0.0,
            "verified_lessons": verified_lessons,
            "hypotheses": hypotheses,
            "learning_ratio": verified_lessons / len(episodes) if episodes else 0.0,
            "repeated_errors": repeated,
            "repeated_error_rate": repeated_rate,
            "reduction_vs_c0": 1.0 - repeated_rate if failures else None,
            "simulated_failures": simulated_failures,
            "real_failures": real_failures,
            "operational_errors": operational_errors,
            "consult_p95_ms": float(np.percentile(latencies, 95)) if latencies.size else None,
            "memory_bytes": client.memory.path.stat().st_size,
        }

    def run_agent_master(self, *, backend: str = "C3", task_id: str = "T12", variant: int = 1, prompt: str = "") -> dict[str, Any]:
        """Ejecuta la edición Blender mantenida por el agente maestro, sin API."""
        from importlib import import_module

        if task_id != "T12":
            raise ValueError("La edición directa del agente maestro está disponible para T12")
        module = import_module(f"tasks.{task_id}.task")
        classes = [value for value in vars(module).values() if isinstance(value, type) and getattr(value, "task_id", None) == task_id]
        task = classes[0](workspace=self.workspace_dir / "MASTER" / task_id / f"{task_id}_v{variant}", variant=variant)
        raw = task.teacher_run()
        verify_module = import_module(f"tasks.{task_id}.verifier")
        verification = verify_module.verify(raw)
        base = f"/artifacts/MASTER/{task_id}/{task_id}_v{variant}"
        image_path = self.workspace_dir / "MASTER" / task_id / f"{task_id}_v{variant}" / "cr7.png"
        blend_path = image_path.with_suffix(".blend")
        master = {
            "id": "agente-maestro-blender",
            "available": image_path.is_file() and blend_path.is_file(),
            "image": f"{base}/cr7.png?t={int(image_path.stat().st_mtime)}" if image_path.is_file() else None,
            "blend": f"{base}/cr7.blend" if blend_path.is_file() else None,
            "metadata": raw,
            "verification": {"passed": verification.passed, "checks": verification.checks, "metrics": verification.metrics},
            "origin": "Edición procedural del agente maestro, ejecutada en Blender headless; no es la foto original.",
        }
        return {"event": {"id": "agente-maestro-blender", "status": "completed" if verification.passed else "error", **master}, "master": master, "state": self.state(backend)}

    def master_status(self, backend: str = "C3") -> dict[str, Any]:
        config = load_config(self.root)
        with self._lock:
            client = self.get(backend)
            latest = client.memory.latest_master_run("T12")
            runs = client.memory.list_master_runs(task_id="T12", limit=10)
        return {**config.public_status(), "latest": latest, "runs": runs}

    def configure_master(self, *, provider: str, model: str, api_key: str) -> dict[str, Any]:
        config = save_config(self.root, provider=provider, model=model, api_key=api_key)
        return config.public_status()

    def run_master(self, *, prompt: str, backend: str = "C3", task_id: str = "T12") -> dict[str, Any]:
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("Escribe un prompt para el cerebro maestro")
        if task_id != "T12":
            raise ValueError("El cerebro maestro ejecuta por ahora la tarea T12 de CR7")
        config = load_config(self.root)
        if not config.configured:
            raise MasterNotConfigured("El cerebro maestro no está configurado. Añade un proveedor y su clave API.")
        run_id = f"master-{time.time_ns()}"
        with self._lock:
            client = self.get(backend)
            client.memory.add_master_run(run_id=run_id, task_id=task_id, prompt=prompt, provider=config.provider, model=config.model, status="pending")
        with self._master_lock:
            try:
                result = execute_master(prompt, root=self.root, task_id=task_id)
                with self._lock:
                    client.memory.update_master_run(
                        run_id,
                        status="completed",
                        image=result["image"],
                        blend=result["blend"],
                        script=result["script"],
                        explanation=f"Ejecutado con {config.provider}/{config.model}; script Blender guardado y render producido.",
                    )
                return {"event": {"id": run_id, "status": "completed", **result}, "state": self.state(backend)}
            except Exception as error:
                with self._lock:
                    client.memory.update_master_run(run_id, status="error", error=str(error))
                return {"event": {"id": run_id, "status": "error", "error": str(error)}, "state": self.state(backend)}

    def rate(self, *, target: str, run_id: str, rating: int, backend: str = "C3") -> dict[str, Any]:
        if target not in {"master", "student"} or rating not in {-1, 1}:
            raise ValueError("Calificación no válida")
        with self._lock:
            client = self.get(backend)
            if target == "student" and client.memory.get_episode(int(run_id)) is None:
                raise ValueError("Episodio del Estudiante no encontrado")
            if target == "master" and not any(item["id"] == run_id for item in client.memory.list_master_runs(limit=1000)):
                raise ValueError("Ejecución del Maestro no encontrada")
            client.memory.add_feedback(target=target, run_id=run_id, rating=rating)
            return {"feedback": {"target": target, "run_id": run_id, "rating": rating}, "state": self.state(backend)}

    def agent_master_artifact(self, backend: str = "C3", task_id: str = "T12") -> dict[str, Any]:
        base_dir = self.workspace_dir / "MASTER" / task_id / f"{task_id}_v1"
        image = base_dir / "cr7.png"
        blend = base_dir / "cr7.blend"
        metadata_path = base_dir / "cr7.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        if image.is_file() and blend.is_file():
            return {
                "id": "agente-maestro-blender",
                "available": True,
                "image": f"/artifacts/MASTER/{task_id}/{task_id}_v1/cr7.png?t={int(image.stat().st_mtime)}",
                "blend": f"/artifacts/MASTER/{task_id}/{task_id}_v1/cr7.blend",
                "metadata": metadata,
                "origin": "Edición procedural del agente maestro, ejecutada en Blender headless; no es la foto original.",
                "verification": {"passed": bool(metadata), "checks": {}, "metrics": {"objects": metadata.get("object_count"), "materials": len({material for row in metadata.get("rows", []) for material in row.get("materials", [])})}},
            }
        manifest_path = PROJECT_ROOT / "static" / "verified" / "cr7_v6" / "manifest.json"
        if task_id == "T12" and manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            base_url = "/static/verified/cr7_v6"
            return {
                "id": manifest["id"],
                "available": True,
                "image": f"{base_url}/{manifest['image']}",
                "detail_image": f"{base_url}/{manifest['detail_image']}",
                "hands_image": f"{base_url}/{manifest['hands_image']}",
                "blend": f"{base_url}/{manifest['blend']}",
                "metadata_url": f"{base_url}/{manifest['metadata']}",
                "metadata": json.loads((manifest_path.parent / manifest["metadata"]).read_text(encoding="utf-8")),
                "origin": manifest["origin"],
                "caption": manifest["caption"],
                "verification": manifest["verification"],
                "identity_verified": False,
                "sha256": manifest["sha256"],
            }
        return {
            "id": "agente-maestro-blender",
            "available": False,
            "image": None,
            "blend": None,
            "metadata": {},
            "origin": "Edición procedural del agente maestro, ejecutada en Blender headless; no es la foto original.",
            "verification": {"passed": False, "checks": {}, "metrics": {"objects": None, "materials": 0}},
        }

    def _research_brain(self, client: Estudiante, episode_id: int) -> dict[str, Any]:
        episode = client.memory.get_episode(episode_id)
        if episode is None:
            return {}
        result: dict[str, Any] = {"episode_id": episode_id, "active_kc": [], "current_risk": None, "changed_synapses": None}
        if client.backend.name == "C3":
            core = client.backend.core
            neutral = LiteCore(LiteConfig(seed=0))
            comparable_kc = min(core.mbon_weights.shape[1], neutral.mbon_weights.shape[1])
            changed = np.abs(core.mbon_weights[:, :comparable_kc] - neutral.mbon_weights[:, :comparable_kc]) > 1e-12
            result.update(
                {
                    "active_kc": core.active_kc(episode.features).tolist(),
                    "current_risk": float(1.0 - core.valence(episode.features)),
                    "changed_synapses": int(changed.sum()),
                    "total_synapses": int(core.mbon_weights.size),
                }
            )
        return result

    def _research_status(self, backend: str) -> dict[str, Any]:
        task_dir = self.workspace_dir / backend / "T13"
        candidates = [path for path in task_dir.glob("T13_v*") if (path / "research.json").is_file()]
        base = max(candidates, key=lambda path: (path / "research.json").stat().st_mtime) if candidates else task_dir / "T13_v1"
        evidence_path = base / "research.json"
        metadata = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.is_file() else {}
        first_page = next((page for page in metadata.get("pages", []) if page.get("loaded")), next(iter(metadata.get("pages", [])), {}))
        image = base / str(first_page.get("screenshot_file", "page_001.png"))
        with self._lock:
            client = self.get(backend)
            latest = next(iter(client.memory.list_episodes(task_id="T13", limit=1)), None)
            brain = self._research_brain(client, latest.id) if latest else {}
        pages = []
        for page in metadata.get("pages", []):
            pages.append(
                {
                    "index": page.get("index"),
                    "title": page.get("title"),
                    "requested_url": page.get("requested_url"),
                    "final_url": page.get("final_url"),
                    "status": page.get("status"),
                    "loaded": page.get("loaded"),
                    "error": page.get("error"),
                    "text_chars": page.get("text_chars"),
                    "text_sha256": page.get("text_sha256"),
                    "screenshot": f"/artifacts/{backend}/T13/{base.name}/{page.get('screenshot_file')}",
                    "excerpts": page.get("excerpts", []),
                    "links": page.get("links", [])[:10],
                }
            )
        return {
            "available": bool(metadata) and image.is_file(),
            "image": f"/artifacts/{backend}/T13/{base.name}/{image.name}?t={int(image.stat().st_mtime)}" if image.is_file() else None,
            "evidence": f"/artifacts/{backend}/T13/{base.name}/research.json" if evidence_path.is_file() else None,
            "metadata": metadata,
            "pages": pages,
            "brain": brain,
            "notice": "Investigación real con Playwright. Los extractos son selección determinista, no una respuesta inventada por un LLM.",
        }

    def brain_capabilities(self, backend: str = "C3") -> dict[str, Any]:
        backend = backend.upper()
        with self._lock:
            client = self.get(backend)
            episodes = client.memory.list_episodes(limit=1000)
            skills = sorted({episode.task_id for episode in episodes if episode.task_id != "AGENT"})
            tags = sorted({tag for episode in episodes for tag in episode.action_signature.context_tags})
            metrics = self._metrics(client)
        return {
            "schema": "estudiante.brain.capabilities.v1",
            "brain": "Estudiante",
            "backend": backend,
            "shared": True,
            "purpose": "Cerebro online compartido para que múltiples agentes LLM consulten, aprendan y continúen el proyecto.",
            "skills": skills,
            "tags": tags,
            "metrics": metrics,
            "endpoints": {
                "snapshot": "GET /api/brain/snapshot?backend=C3",
                "consult": "POST /api/brain/consult",
                "teach": "POST /api/brain/teach",
                "expertise": "GET /api/brain/expertise?skill=video",
                "handoff": "GET /api/brain/handoff?backend=C3",
                "handoff_markdown": "GET /api/brain/handoff.md?backend=C3",
                "evolution": "GET /api/brain/evolution?backend=C3",
                "evolve": "POST /api/brain/evolve",
            },
            "protocol": [
                "1. Leer snapshot o expertise antes de actuar.",
                "2. Consultar el riesgo antes de ejecutar una acción.",
                "3. Enseñar el resultado verificado con agent, model y evidencia.",
                "4. Usar external_id para evitar duplicados.",
                "5. Consultar /api/brain/evolution y completar las tareas del nivel actual.",
                "6. Proponer mutaciones, pero aplicarlas solo con benchmark verificado.",
            ],
        }

    def _sync_questions(self, client: Estudiante, backend: str) -> list[dict[str, Any]]:
        episodes = client.memory.list_episodes(limit=1000)
        lessons = client.memory.list_lessons()
        added = 0
        for item in question_candidates(episodes, lessons):
            added += int(client.memory.add_question(
                question_id=item["id"], backend=backend, question=item["question"],
                reason=item["reason"], priority=item["priority"], kind=item["kind"],
                episode_id=item.get("episode_id"), curriculum_id=item.get("curriculum_id"),
            ))
        return client.memory.list_questions(backend, limit=50)

    def brain_evolution(self, backend: str = "C3") -> dict[str, Any]:
        backend = backend.upper()
        with self._lock:
            client = self.get(backend)
            episodes = client.memory.list_episodes(limit=1000)
            lessons = client.memory.list_lessons()
            metrics = self._metrics(client)
            questions = self._sync_questions(client, backend)
            mutations = client.memory.list_mutations(backend)
            core = client.backend.core.snapshot() if backend == "C3" else {}
            proposals = mutation_candidates(core, metrics) if backend == "C3" else []
            return {
                "schema": "estudiante.brain.evolution.v1",
                "backend": backend,
                "curriculum": curriculum_view(episodes),
                "questions": questions,
                "architecture": architecture_summary(client.memory.get_architecture_state(backend), mutations),
                "core": core,
                "mutation_proposals": proposals,
                "mutations": mutations,
                "metrics": metrics,
                "notice": "El Estudiante genera preguntas y propone mutaciones; solo aplica cambios con benchmark verificado. No afirma consciencia ni biología.",
            }

    def _evolution_mutation(self, client: Estudiante, backend: str, mutation_id: str) -> dict[str, Any]:
        mutation = client.memory.get_mutation(backend, mutation_id)
        if mutation is not None:
            return mutation
        candidate = next((item for item in mutation_candidates(client.backend.core.snapshot(), self._metrics(client)) if item["id"] == mutation_id), None)
        if candidate is None:
            raise ValueError("Mutación desconocida")
        client.memory.add_mutation(
            mutation_id=candidate["id"], backend=backend, kind=candidate["kind"],
            title=candidate["title"], hypothesis=candidate["hypothesis"], params=candidate["params"],
        )
        return client.memory.get_mutation(backend, mutation_id)

    def brain_evolve(self, payload: dict[str, Any]) -> dict[str, Any]:
        backend = str(payload.get("backend", "C3")).upper()
        action = str(payload.get("action", "reflect"))
        if action == "benchmark":
            if backend != "C3":
                raise ValueError("Las mutaciones del núcleo solo están disponibles en C3")
            mutation_id = str(payload.get("mutation_id", "")).strip()
            with self._lock:
                client = self.get(backend)
                mutation = self._evolution_mutation(client, backend, mutation_id)
                if mutation["status"] == "applied":
                    return {"added": False, "mutation": mutation, "evolution": self.brain_evolution(backend)}
                episodes = client.memory.list_episodes(limit=1)
                after_episode_id = int(episodes[0].id) if episodes else 0
                core_copy = copy.deepcopy(client.backend.core)
            evidence = run_core_benchmark(core_copy, mutation, episode_id=after_episode_id)
            with self._lock:
                client = self.get(backend)
                mutation = client.memory.get_mutation(backend, mutation_id)
                if mutation["status"] == "applied":
                    return {"added": False, "mutation": mutation, "evolution": self.brain_evolution(backend)}
                client.memory.add_architecture_benchmark(backend=backend, mutation_id=mutation_id, evidence=evidence)
                return {"added": True, "benchmark": evidence, "mutation": mutation, "evolution": self.brain_evolution(backend)}
        with self._lock:
            client = self.get(backend)
            if action == "reflect":
                return self.brain_evolution(backend)
            if action == "resolve_question":
                question_id = str(payload.get("question_id", ""))
                if not question_id or not client.memory.resolve_question(backend, question_id):
                    raise ValueError("Pregunta inexistente o ya resuelta")
                return self.brain_evolution(backend)
            if action == "propose":
                mutation_id = str(payload.get("mutation_id", "")).strip()
                kind = str(payload.get("kind", "")).strip()
                title = str(payload.get("title", "")).strip()
                hypothesis = str(payload.get("hypothesis", "")).strip()
                params = payload.get("params", {})
                if not mutation_id or kind not in {"neurogenesis", "sparsity"} or not title or not hypothesis or not isinstance(params, dict):
                    raise ValueError("Propuesta incompleta o tipo de mutación no válido")
                added = client.memory.add_mutation(
                    mutation_id=mutation_id, backend=backend, kind=kind, title=title,
                    hypothesis=hypothesis, params=params,
                )
                return {"added": added, "evolution": self.brain_evolution(backend)}
            if action != "apply_mutation":
                raise ValueError("Acción evolutiva desconocida")
            if backend != "C3":
                raise ValueError("Las mutaciones del núcleo solo están disponibles en C3")
            mutation_id = str(payload.get("mutation_id", "")).strip()
            mutation = self._evolution_mutation(client, backend, mutation_id)
            if mutation["status"] == "applied":
                return {"added": False, "mutation": mutation, "evolution": self.brain_evolution(backend)}
            episodes = client.memory.list_episodes(limit=1)
            after_episode_id = int(episodes[0].id) if episodes else 0
            evidence = payload.get("evidence", {})
            if not payload.get("verified") or not isinstance(evidence, dict):
                raise ValueError("La mutación requiere verified=true y el hash de un benchmark ejecutado por el servidor")
            sha256 = str(evidence.get("benchmark_sha256", ""))
            stored = client.memory.get_architecture_benchmark(backend, sha256)
            if stored is None:
                raise ValueError("Benchmark no encontrado: ejecuta action=benchmark y conserva su benchmark_sha256")
            if evidence_hash(stored) != sha256 or stored.get("mutation_id") != mutation_id or stored.get("mutation_params") != mutation["params"]:
                raise ValueError("El benchmark no corresponde a esta mutación o fue modificado")
            if int(stored.get("episode_id", -1)) != after_episode_id:
                raise ValueError("Benchmark obsoleto: hubo episodios posteriores; ejecuta action=benchmark otra vez")
            valid, reasons = validate_mutation_evidence(stored)
            if not valid:
                raise ValueError("Benchmark rechazado: " + ", ".join(reasons))
            evidence = stored
            mutation["after_episode_id"] = after_episode_id
            self._apply_core_mutation(client, mutation)
            client.memory.update_mutation(
                backend, mutation_id, status="applied", evidence=evidence,
                applied_at=datetime.now(timezone.utc).isoformat(),
            )
            row = client.memory.get_mutation(backend, mutation_id)
            client.memory.connection.execute(
                "UPDATE architecture_mutations SET after_episode_id = ? WHERE id = ? AND backend = ?",
                (after_episode_id, mutation_id, backend),
            )
            client.memory.connection.commit()
            current = client.memory.get_architecture_state(backend) or {"version": 1, "kc_added": 0, "kc_per_pattern": 8, "profile": {}}
            added_kc = int(mutation["params"].get("new_kc", 0)) if mutation["kind"] == "neurogenesis" else 0
            sparsity = int(mutation["params"].get("kc_per_pattern", current["kc_per_pattern"])) if mutation["kind"] == "sparsity" else int(current["kc_per_pattern"])
            profile = dict(current.get("profile", {}))
            profile[mutation_id] = mutation["params"]
            client.memory.set_architecture_state(
                backend, version=int(current.get("version", 1)) + 1,
                kc_added=int(current.get("kc_added", 0)) + added_kc,
                kc_per_pattern=sparsity, profile=profile,
            )
            run_id = f"evolution-{time.time_ns()}"
            self._record_step(
                run_id=run_id, backend=backend, task_id="ARCHITECTURE", stage="evolution",
                status="ok", title="Mutación arquitectónica aplicada",
                detail=f"{mutation_id} · benchmark verificado · núcleo {client.backend.core.snapshot()['n_kc']} KC.",
                source="evolución C3", metadata={"mutation": row, "core": client.backend.core.snapshot()},
            )
            return {"added": True, "mutation": row, "evolution": self.brain_evolution(backend)}

    def _workspace_artifacts(self, backend: str, limit: int = 100) -> list[dict[str, Any]]:
        root = self.workspace_dir / backend.upper()
        if not root.is_dir():
            return []
        files = [path for path in root.rglob("*") if path.is_file() and not path.name.endswith(".blend1")]
        files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
        artifacts = []
        for path in files[:limit]:
            relative = path.relative_to(self.workspace_dir)
            artifacts.append(
                {
                    "name": path.name,
                    "url": f"/artifacts/{relative.as_posix()}",
                    "size": path.stat().st_size,
                    "kind": path.suffix.lower().lstrip(".") or "file",
                    "modified_ts": path.stat().st_mtime,
                }
            )
        return artifacts

    def brain_snapshot(self, backend: str = "C3", limit: int = 100) -> dict[str, Any]:
        backend = backend.upper()
        state = self.state(backend)
        limit = min(1000, max(1, int(limit)))
        with self._lock:
            memory = self.get(backend).memory
            contributions = memory.list_contributions(limit=limit)
            episodes = [self._episode_dict(episode) for episode in memory.list_episodes(limit=limit)]
            lessons = [{"id": lesson.id, "episode_ids": lesson.episode_ids, "rule": lesson.rule,
                        "status": lesson.status, "created_at": lesson.created_at}
                       for lesson in memory.list_lessons()[:limit]]
        return {
            "schema": "estudiante.brain.snapshot.v1",
            "backend": backend,
            "capabilities": self.brain_capabilities(backend),
            "metrics": state["metrics"],
            "core": state["core"],
            "episodes": episodes,
            "lessons": lessons,
            "trace": state["trace"],
            "contributions": [item.to_dict() for item in contributions],
            "artifacts": self._workspace_artifacts(backend, limit=limit),
            "notice": "Memoria compartida del Estudiante. Solo las lecciones verificadas deben tratarse como conocimiento experto.",
        }

    def brain_consult(
        self,
        *,
        backend: str = "C3",
        task_id: str,
        tool: str,
        op: str,
        params: dict[str, Any] | None = None,
        context_tags: list[str] | tuple[str, ...] = (),
        agent: str = "external",
        model: str = "unknown",
    ) -> dict[str, Any]:
        backend = backend.upper()
        action = ActionSignature(tool, op, params or {}, tuple(context_tags))
        run_id = f"external-consult-{time.time_ns()}"
        with self._lock:
            client = self.get(backend)
            response = client.consult(task_id, action)
            active = client.backend.core.active_kc(action.feature_vector()).tolist() if backend == "C3" else []
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="brain",
                status="ok",
                title=f"Consulta externa de {agent}/{model}",
                detail=f"Riesgo {response.risk:.3f} · confianza {response.confidence:.3f}. {response.advice}",
                source=f"agente externo {agent}/{model}",
                metadata={"risk": response.risk, "confidence": response.confidence, "active_kc": active},
            )
        return {
            "schema": "estudiante.brain.consult.v1",
            "backend": backend,
            "task_id": task_id,
            "action": action.to_dict(),
            "risk": response.risk,
            "confidence": response.confidence,
            "evidence": response.evidence,
            "advice": response.advice,
            "active_kc": active,
            "agent": agent,
            "model": model,
        }

    def brain_teach(
        self,
        *,
        backend: str = "C3",
        task_id: str,
        tool: str,
        op: str,
        params: dict[str, Any] | None = None,
        context_tags: list[str] | tuple[str, ...] = (),
        outcome: str,
        error_class: str = "",
        error_detail: str = "",
        cause: str = "",
        remedy: str = "",
        verified: bool = False,
        reward: float | None = None,
        agent: str = "external",
        model: str = "unknown",
        prompt: str = "",
        evidence: dict[str, Any] | None = None,
        external_id: str | None = None,
    ) -> dict[str, Any]:
        from estudiante.protocol import Registro

        backend = backend.upper()
        if outcome not in {"ok", "fail", "partial"}:
            raise ValueError("outcome debe ser ok, fail o partial")
        action = ActionSignature(tool, op, params or {}, tuple(context_tags))
        run_id = f"external-teach-{time.time_ns()}"
        with self._run_lock:
            with self._lock:
                client = self.get(backend)
                if external_id:
                    existing = client.memory.find_contribution(external_id)
                    if existing is not None:
                        return {
                            "added": False,
                            "episode_id": existing.episode_id,
                            "contribution": existing.to_dict(),
                            "state": self.state(backend),
                        }
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="agent",
                    status="error" if outcome != "ok" else "ok",
                    title=f"Enseñanza recibida de {agent}/{model}",
                    detail=prompt or cause or f"Resultado {outcome} para {task_id}.",
                    source=f"agente externo {agent}/{model}",
                    metadata={"external_id": external_id, "verified": verified},
                )
                episode_id = client.record(
                    Registro(
                        task_id=task_id,
                        action_signature=action,
                        outcome=outcome,
                        error_class=error_class,
                        error_detail=error_detail[:240],
                        cause_hypothesis=cause or remedy or prompt[:240] or f"Enseñanza de {agent}/{model}",
                        verified_by_retry=bool(verified),
                        reward=float(reward) if reward is not None else (1.0 if outcome == "ok" else -1.0),
                        master_tokens=0,
                    )
                )
                contribution = client.memory.add_contribution(
                    episode_id=episode_id,
                    agent=agent,
                    model=model,
                    kind="verified_lesson" if verified else "hypothesis",
                    external_id=external_id,
                    prompt=prompt,
                    detail=remedy or cause,
                    evidence=evidence,
                )
                client.memory.attach_learning_steps(run_id=run_id, episode_id=episode_id)
                brain = self._research_brain(client, episode_id)
                brain.update({"backend": backend, "learning_mode": "castigo" if outcome != "ok" else "refuerzo_positivo"})
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="learning",
                    status="ok",
                    title="Aprendizaje externo aplicado" if verified else "Hipótesis externa registrada",
                    detail=(
                        f"Episodio #{episode_id} · {agent}/{model} · "
                        f"{brain.get('changed_synapses', 0)} sinapsis modificadas."
                        if backend == "C3"
                        else f"Episodio #{episode_id} guardado en la memoria {backend}."
                    ),
                    source=f"cerebro {backend}",
                    metadata=brain,
                )
        result = {
            "added": True,
            "episode_id": episode_id,
            "contribution": contribution.to_dict(),
            "brain": brain,
            "state": self.state(backend),
        }
        # El respaldo ocurre fuera de los candados para no bloquear lecturas.
        # Sin DSN configurado no se importa nada ni cambia el comportamiento.
        import os as _os
        backup = None
        if backend == "C3" and _os.environ.get("ESTUDIANTE_PG_DSN", "").strip():
            try:
                from estudiante.persistence.auto_backup import backup_after_teach
                backup = backup_after_teach(self)
            except Exception as exc:  # se informa, no se oculta
                backup = {"error": f"{type(exc).__name__}: {exc}"}
        if backup is not None:
            result["backup"] = backup
        return result

    def brain_expertise(self, backend: str = "C3", skill: str = "", limit: int = 30) -> dict[str, Any]:
        backend = backend.upper()
        needle = skill.strip().lower()
        with self._lock:
            client = self.get(backend)
            episodes = list(reversed(client.memory.list_episodes(limit=1000)))
            if needle:
                selected = []
                for episode in episodes:
                    action = episode.action_signature
                    haystack = " ".join(
                        [
                            episode.task_id,
                            action.tool,
                            action.op,
                            " ".join(action.context_tags),
                            episode.cause_hypothesis,
                        ]
                    ).lower()
                    if needle in haystack:
                        selected.append(episode)
            else:
                selected = episodes
            selected = selected[:limit]
            ids = {episode.id for episode in selected}
            lessons = [lesson for lesson in client.memory.list_lessons() if ids.intersection(lesson.episode_ids)]
            contributions = [
                item.to_dict()
                for item in client.memory.list_contributions(limit=100)
                if item.episode_id in ids
            ]
        return {
            "schema": "estudiante.brain.expertise.v1",
            "backend": backend,
            "skill": skill,
            "episodes": [self._episode_dict(episode) for episode in selected],
            "lessons": [
                {"id": lesson.id, "episode_ids": lesson.episode_ids, "rule": lesson.rule, "status": lesson.status, "created_at": lesson.created_at}
                for lesson in lessons
            ],
            "contributions": contributions,
            "notice": (
                "No hay episodios verificados para esta habilidad; no se debe afirmar experiencia."
                if not selected
                else "Experiencia basada únicamente en episodios registrados; verificar evidencia antes de reutilizar."
            ),
        }

    def brain_exchange(self) -> dict[str, Any]:
        """Catálogo público de evidencias compartidas, independiente del disco efímero."""
        path = PROJECT_ROOT / "static" / "brain_exchange" / "index.json"
        if not path.is_file():
            return {"schema": "estudiante.brain_exchange.v1", "items": []}
        return json.loads(path.read_text(encoding="utf-8"))

    def brain_handoff(self, backend: str = "C3", skill: str = "") -> dict[str, Any]:
        expertise = self.brain_expertise(backend, skill=skill, limit=50)
        snapshot = self.brain_snapshot(backend, limit=50)
        lines = [
            "# Estudiante · transferencia de cerebro a otro agente LLM",
            "",
            f"- Backend: `{backend.upper()}`",
            f"- Habilidad consultada: `{skill or 'todas'}`",
            f"- Episodios totales: {snapshot['metrics']['episodes']}",
            f"- Lecciones verificadas: {snapshot['metrics']['verified_lessons']}",
            f"- Errores operativos: {snapshot['metrics']['operational_errors']}",
            "",
            "## Protocolo para el agente receptor",
            "",
            "1. Lee esta memoria antes de actuar.",
            "2. Consulta `/api/brain/consult` con la acción prevista.",
            "3. Ejecuta la tarea y conserva evidencia.",
            "4. Enseña el resultado con `/api/brain/teach`, indicando agente, modelo y `external_id`.",
            "5. No presentes episodios no verificados como conocimiento experto.",
            "6. Lee `/api/brain/exchange` para obtener informes, renders e inventarios compartidos sin copiar y pegar.",
            "",
            "## Lecciones transferibles",
            "",
        ]
        if expertise["lessons"]:
            for lesson in expertise["lessons"][:20]:
                lines.append(f"- Episodios {lesson['episode_ids']} · {lesson['status']}: {lesson['rule']}")
        else:
            lines.append("- No hay lecciones para esta habilidad.")
        lines.extend(["", "## Artefactos recientes", ""])
        for artifact in snapshot["artifacts"][:20]:
            lines.append(f"- {artifact['name']} · {artifact['url']}")
        markdown = "\n".join(lines) + "\n"
        return {**expertise, "handoff_markdown": markdown, "artifacts": snapshot["artifacts"], "exchange": self.brain_exchange(), "metrics": snapshot["metrics"]}

    def sync_status(self, backend: str) -> dict[str, Any]:
        with self._lock:
            client = self.get(backend)
            steps = list(reversed(client.memory.list_learning_steps(backend=backend.upper(), limit=100)))
            return {
                "backend": backend.upper(),
                "trace": [step.to_dict() for step in steps],
                "contributions": [item.to_dict() for item in client.memory.list_contributions(limit=50)],
                "jobs": self._public_jobs(),
            }

    def state(self, backend: str) -> dict[str, Any]:
        with self._lock:
            client = self.get(backend)
            episodes = client.memory.list_episodes(limit=30)
            lessons = client.memory.list_lessons()[:30]
            runs = client.memory.list_runs()[-30:]
            steps = list(reversed(client.memory.list_learning_steps(backend=backend.upper(), limit=100)))
            core_snapshot = client.backend.core.snapshot() if backend.upper() == "C3" else None
            return {
                "backend": backend.upper(),
                "episodes": [self._episode_dict(episode) for episode in episodes],
                "lessons": [
                    {
                        "id": lesson.id,
                        "episode_ids": lesson.episode_ids,
                        "rule": lesson.rule,
                        "status": lesson.status,
                        "created_at": lesson.created_at,
                    }
                    for lesson in lessons
                ],
                "runs": [
                    {
                        "run_id": run.run_id,
                        "task_id": run.task_id,
                        "seed": run.seed,
                        "success": run.success,
                        "attempts": run.attempts,
                        "repeated_errors": run.repeated_errors,
                        "master_tokens": run.master_tokens,
                        "consult_ms": run.consult_ms,
                    }
                    for run in runs
                ],
                "neuromod": client.neuromod.to_dict(),
                "controls": {
                    "plasticity_scale": client.neuromod.plasticity_scale,
                    "verification_required": client.neuromod.verification_required,
                    "evidence_k": client.neuromod.evidence_k,
                    "write_gain": client.neuromod.write_gain,
                },
                "core": core_snapshot,
                "metrics": self._metrics(client),
                "cortical": observe_cortical(reversed(client.memory.list_episodes(limit=100_000))),
                "curriculum": curriculum_view(client.memory.list_episodes(limit=1000)),
                "architecture": architecture_summary(client.memory.get_architecture_state(backend.upper()), client.memory.list_mutations(backend.upper())),
                "thor": self._avatar_status(backend.upper(), "T11", "thor"),
                "cr7": self._avatar_status(backend.upper(), "T12", "cr7"),
                "research": self._research_status(backend.upper()),
                "master": self.master_status(backend.upper()),
                "agent_master": self.agent_master_artifact(backend.upper()),
                "feedback": client.memory.list_feedback(limit=20),
                "contributions": [item.to_dict() for item in client.memory.list_contributions(limit=30)],
                "trace": [step.to_dict() for step in steps],
                "jobs": self._public_jobs(),
            }

    def _thor_status(self, backend: str = "C3") -> dict[str, Any]:
        return self._avatar_status(backend, "T11", "thor")

    def _avatar_status(self, backend: str, task_id: str, stem: str) -> dict[str, Any]:
        is_cr7 = task_id == "T12"
        candidates = (4, 3, 2, 1) if is_cr7 else (1,)
        base = next((self.workspace_dir / backend / task_id / f"{task_id}_v{variant}" for variant in candidates if (self.workspace_dir / backend / task_id / f"{task_id}_v{variant}" / f"{stem}.png").is_file() and (self.workspace_dir / backend / task_id / f"{task_id}_v{variant}" / f"{stem}.blend").is_file()), self.workspace_dir / backend / task_id / f"{task_id}_v1")
        variant = int(base.name.rsplit("_v", 1)[-1])
        image = base / f"{stem}.png"
        detail_image = base / f"{stem}_detail.png"
        blend = base / f"{stem}.blend"
        metadata_path = base / f"{stem}.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        relative = f"{backend}/{task_id}/{base.name}"
        return {
            "available": image.is_file() and blend.is_file(),
            "variant": variant,
            "image": f"/artifacts/{relative}/{stem}.png?t={int(image.stat().st_mtime)}" if image.is_file() else None,
            "detail_image": f"/artifacts/{relative}/{stem}_detail.png?t={int(detail_image.stat().st_mtime)}" if detail_image.is_file() else None,
            "blend": f"/artifacts/{relative}/{stem}.blend" if blend.is_file() else None,
            "metadata_url": f"/artifacts/{relative}/{stem}.json" if metadata_path.is_file() else None,
            "designation": "CR7 · avatar futbolistico estilizado" if is_cr7 else "Thor nordico estilizado · avatar original de ficcion",
            "disclaimer": "Avatar procedural inspirado en un personaje publico; no es un escaneo biometrico ni una reproduccion fotografica." if is_cr7 else "No es una persona real ni una copia de un activo existente. Modelo computacional hipotetico; sin validacion biologica.",
            "reference": "/static/references/cr7_reference.jpg" if is_cr7 else None,
            "reference_source": "Getty Images · retrato Portugal, EURO 2024" if is_cr7 else None,
            "metadata": metadata,
        }

    @staticmethod
    def _action(
        task_id: str,
        variant: int,
        plan_mode: str,
        *,
        instruction: str = "",
        urls: list[str] | None = None,
        runtime: dict[str, Any] | None = None,
    ) -> tuple[TaskSpec, ActionSignature]:
        from bench.scenario import TASKS, risky_action, safe_action

        spec = next((task for task in TASKS if task.task_id == task_id), None)
        if task_id == "T13":
            spec = TaskSpec(
                task_id="T13",
                tool="browser.research",
                op="open_read_evidence",
                risky_params={"verification": "none"},
                context_tags=("browser", "playwright", "readonly", "research"),
                error_class="research_evidence_error",
            )
            try:
                targets = normalize_urls(urls, instruction, limit=variant)
                url_error = ""
            except ValueError as error:
                targets = [str(url) for url in (urls or []) if str(url).strip()][:variant]
                url_error = str(error)
            params = {
                "targets": targets,
                "query": research_query(instruction)[:240],
                "max_pages": variant,
                "verification": "sha256+screenshot" if plan_mode == "safe" else "none",
                "variant": variant,
            }
            if url_error:
                params["url_error"] = url_error
            action = ActionSignature(spec.tool, spec.op, params, spec.context_tags + (f"v{variant}",))
        elif task_id in ("T11", "T12"):
            spec = TaskSpec(**(THOR_TASK if task_id == "T11" else CR7_TASK))
            params = {**spec.risky_params, "detail": "high" if plan_mode == "safe" else "low", "variant": variant}
            tags = spec.context_tags + (f"v{variant}",)
            if task_id == "T12" and variant in {4, 5, 6}:
                params.update({"detail": "macroscopic", "curriculum_id": "L1-3D-MACRO", "anatomy": "adult", "identity_claim": False})
                tags += ("macroscopic", "3d_modeling", "curriculum")
                if variant in {5, 6}:
                    params.update({"detail": "anatomical", "curriculum_id": "L2-ANATOMY", "reference": "cr7_reference.jpg", "five_fingers_per_hand": True, "macroscopic_symmetry": True})
                    tags += ("anatomical", "fingers", "muscles", "symmetry", "reference_comparison")
            action = ActionSignature(spec.tool, spec.op, params, tags)
        else:
            if spec is None:
                raise ValueError("Tarea desconocida")
            action = safe_action(spec, variant) if plan_mode == "safe" else risky_action(spec, variant)
        if runtime:
            action = ActionSignature(
                action.tool,
                action.op,
                {**action.params, "runtime": runtime},
                action.context_tags,
            )
        return spec, action

    def preview(self, *, backend: str, task_id: str, variant: int = 1, plan_mode: str = "safe", instruction: str = "", urls: list[str] | None = None) -> dict[str, Any]:
        self._validate_run_args(backend, task_id, variant, plan_mode)
        if plan_mode not in ("safe", "risky"):
            raise ValueError("El plan debe ser safe o risky")
        with self._lock:
            client = self.get(backend)
            _, action = self._action(task_id, variant, plan_mode, instruction=instruction, urls=urls)
            response = client.consult(task_id, action)
            active = client.backend.core.active_kc(action.feature_vector()).tolist() if backend.upper() == "C3" else []
            return {
                "task_id": task_id,
                "variant": variant,
                "plan_mode": plan_mode,
                "risk": response.risk,
                "confidence": response.confidence,
                "advice": response.advice,
                "action": action.to_dict(),
                "active_kc": active,
                "feature_indices": [int(index) for index in np.flatnonzero(action.feature_vector())],
            }

    def thor_evidence(self, backend: str = "C3") -> dict[str, Any]:
        """Compara el estado real con un núcleo virgen usando las mismas firmas."""
        with self._lock:
            client = self.get(backend)
            if backend.upper() != "C3":
                return {"backend": backend.upper(), "available": False, "reason": "La evidencia de plasticidad requiere C3"}
            core = client.backend.core
            neutral = LiteCore(LiteConfig(seed=0))
            neutral_risks, learned_risks, safe_risks, codes = [], [], [], []
            for variant in (1, 2, 3):
                _, risky = self._action("T11", variant, "risky")
                _, safe = self._action("T11", variant, "safe")
                features = risky.feature_vector()
                neutral_risks.append(1.0 - neutral.valence(features))
                learned_risks.append(1.0 - core.valence(features))
                safe_risks.append(1.0 - core.valence(safe.feature_vector()))
                codes.append({"variant": variant, "active_kc": core.active_kc(features).tolist()})
            changed = np.abs(core.mbon_weights - neutral.mbon_weights) > 1e-12
            episodes = []
            for episode in reversed(client.memory.list_episodes(task_id="T11", limit=30)):
                active = core.active_kc(episode.features).tolist()
                episodes.append({
                    **self._episode_dict(episode),
                    "current_risk": 1.0 - core.valence(episode.features),
                    "active_kc": active,
                    "feature_indices": [int(index) for index in np.flatnonzero(episode.features)],
                })
            return {
                "backend": "C3",
                "available": True,
                "neutral_mean_risk": float(np.mean(neutral_risks)),
                "learned_mean_risk": float(np.mean(learned_risks)),
                "risk_increase": float(np.mean(learned_risks) - np.mean(neutral_risks)),
                "neutral_risks": neutral_risks,
                "learned_risks": learned_risks,
                "safe_risks": safe_risks,
                "codes": codes,
                "changed_synapses": int(changed.sum()),
                "total_synapses": int(changed.size),
                "mean_weight": float(core.mbon_weights.mean()),
                "neutral_mean_weight": float(neutral.mbon_weights.mean()),
                "episodes": episodes,
                "meaning": "El núcleo asocia la firma de la acción incompleta con valencia negativa; la firma segura recupera una valoración menos penalizada.",
            }

    def run(
        self,
        *,
        backend: str,
        task_id: str,
        variant: int = 1,
        plan_mode: str = "safe",
        instruction: str = "",
        urls: list[str] | None = None,
        allow_private: bool = False,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        backend = backend.upper()
        self._validate_run_args(backend, task_id, variant, plan_mode)
        if task_id not in {f"T{index:02d}" for index in range(1, 14)}:
            raise ValueError("Tarea desconocida")
        run_id = run_id or f"web-{time.time_ns()}"
        run_started = time.perf_counter()
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="prompt",
            status="ok",
            title="Prompt recibido",
            detail=instruction[:1000] or f"Plan {plan_mode} para {task_id} v{variant}.",
            source="usuario",
            metadata={"variant": variant, "plan_mode": plan_mode},
            started=run_started,
        )
        try:
            research_urls, runtime, preparation_error = self._runtime_diagnostics(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                urls=urls,
                instruction=instruction,
                variant=variant,
                allow_private=allow_private,
            )
        except Exception as error:
            info = classify_exception(error)
            research_urls = None
            runtime = {"python": platform.python_version(), "diagnostic_exception": info.error_class}
            preparation_error = info
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="preflight",
                status="error",
                title="El diagnóstico preparatorio falló",
                detail=info.detail,
                source="diagnóstico",
                metadata=info.metadata,
                started=run_started,
            )

        with self._lock:
            client = self.get(backend)
            spec, action = self._action(
                task_id,
                variant,
                plan_mode,
                instruction=instruction,
                urls=research_urls,
                runtime=runtime,
            )
            learning_source = client.memory.latest_master_run(task_id, rating=1) if task_id == "T12" else None
            if learning_source:
                action = ActionSignature(
                    action.tool,
                    action.op,
                    {**action.params, "teacher_source": learning_source["id"]},
                    action.context_tags,
                )
            consult_started = time.perf_counter()
            consultation = client.consult(task_id, action)
            consult_ms = (time.perf_counter() - consult_started) * 1000.0
            active_kc = client.backend.core.active_kc(action.feature_vector()).tolist() if backend == "C3" else []
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="brain",
                status="ok",
                title="Consulta al cerebro Estudiante",
                detail=f"Riesgo {consultation.risk:.3f} · confianza {consultation.confidence:.3f}. {consultation.advice}",
                source=f"cerebro {backend}",
                metadata={
                    "risk": consultation.risk,
                    "confidence": consultation.confidence,
                    "advice": consultation.advice,
                    "active_kc": active_kc,
                },
                started=consult_started,
            )

        student_workspace = self.workspace_dir / backend / task_id
        environment = None
        artifacts: list[dict[str, Any]] = []
        environment_passed = False
        environment_checks: dict[str, bool] = {}
        environment_metrics: dict[str, Any] = {}
        environment_exception: str | None = None
        error_class = ""
        error_detail = ""
        remedy = ""
        if preparation_error:
            environment_exception = preparation_error.detail
            error_class = preparation_error.error_class
            error_detail = preparation_error.detail[:240]
            remedy = preparation_error.remedy
            environment_checks = {"environment_ready": False}
            environment_metrics = {"runtime": runtime}
        else:
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="task",
                status="running",
                title=f"Ejecutando {task_id} en el entorno real",
                detail=instruction[:500] or "Ejecución determinista.",
                source="entorno",
                started=run_started,
            )
            try:
                environment = run_environment_task(
                    task_id,
                    variant=variant,
                    workspace=student_workspace,
                    urls=research_urls,
                    instruction=instruction,
                    allow_private=allow_private,
                    step_callback=self._step_callback(run_id=run_id, backend=backend, task_id=task_id),
                )
                environment_passed = bool(getattr(environment, "passed", False))
                environment_checks = getattr(environment, "checks", {})
                environment_metrics = getattr(environment, "metrics", {})
                environment_exception = getattr(environment, "exception", None)
                artifacts = self._artifact_payload(backend, getattr(environment, "artifacts", []))
                if environment_exception:
                    info = classify_exception(environment_exception)
                    error_class = getattr(environment, "error_class", "") or info.error_class
                    error_detail = (getattr(environment, "error_detail", "") or info.detail)[:240]
                    remedy = info.remedy
                elif not environment_passed:
                    error_class = getattr(environment, "error_class", "") or "verification_failed"
                    error_detail = (getattr(environment, "error_detail", "") or "[REAL] El verificador del entorno detectó un fallo.")[:240]
                    failed = [name for name, ok in environment_checks.items() if not ok]
                    remedy = "Corregir las comprobaciones fallidas: " + ", ".join(failed)
            except Exception as error:
                info = classify_exception(error)
                environment_passed = False
                environment_checks = {"task_completed": False}
                environment_metrics = {"runtime": runtime}
                environment_exception = f"{type(error).__name__}: {error}"
                error_class = info.error_class
                error_detail = info.detail[:240]
                remedy = info.remedy
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="task",
                    status="error",
                    title="La ejecución terminó con una excepción",
                    detail=environment_exception[-1000:],
                    source="entorno",
                    metadata=info.metadata,
                    started=run_started,
                )

        simulated = plan_mode == "risky" and not preparation_error and environment is not None and getattr(environment, "exception", None) is None and environment_passed
        if simulated:
            outcome = "fail"
            error_class = spec.error_class
            error_detail = "[SIMULADO] El docente inyectó un error para entrenar transferencia."
            remedy = "Reintentar con el plan seguro y verificar el resultado."
            reward = -1.0
            tokens = 180
        elif preparation_error or environment is None or environment_exception or not environment_passed:
            outcome = "fail"
            error_class = error_class or "verification_failed"
            error_detail = error_detail or "[REAL] El verificador del entorno detectó un fallo."
            remedy = remedy or "Revisar la traza del fallo antes de repetir."
            reward = -1.0
            tokens = 180
        else:
            outcome = "ok"
            error_class = ""
            error_detail = ""
            remedy = ""
            reward = 1.0
            tokens = 120

        cause = (
            f"{error_class}: {remedy}"
            if outcome == "fail"
            else instruction[:240] or f"Plan {plan_mode} verificado para {task_id} v{variant}"
        )
        self._record_step(
            run_id=run_id,
            backend=backend,
            task_id=task_id,
            stage="episode",
            status="running",
            title="Registrando episodio y lección",
            detail=f"Resultado {outcome} · clase {error_class or 'éxito'}.",
            source="memoria",
            started=run_started,
        )
        with self._lock:
            from estudiante.protocol import Registro

            episode_id = client.record(
                Registro(
                    task_id=task_id,
                    action_signature=action,
                    outcome=outcome,
                    error_class=error_class,
                    error_detail=error_detail[:240],
                    cause_hypothesis=cause,
                    verified_by_retry=True,
                    reward=reward,
                    master_tokens=tokens,
                )
            )
            client.memory.attach_learning_steps(run_id=run_id, episode_id=episode_id)
            prior = list(reversed(client.memory.list_episodes(limit=1000)))
            prior_failures = [
                (episode.action_signature, episode.error_class)
                for episode in prior
                if episode.failed and episode.id != episode_id
            ]
            from bench.scenario import is_repeated_error

            repeated = int(outcome == "fail" and is_repeated_error(action, error_class, prior_failures))
            client.register_run(
                run_id=run_id,
                condition=backend,
                task_id=task_id,
                seed=variant,
                success=int(outcome == "ok"),
                attempts=1,
                repeated_errors=repeated,
                master_tokens=tokens,
                consult_ms=consult_ms,
            )
            brain = self._research_brain(client, episode_id)
            brain.update(
                {
                    "backend": backend,
                    "risk_before": consultation.risk,
                    "risk_after": brain.get("current_risk"),
                    "learning_mode": "castigo" if outcome == "fail" else "refuerzo_positivo",
                    "repeated_error": bool(repeated),
                }
            )
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="episode",
                status="ok",
                title=f"Episodio #{episode_id} guardado",
                detail=f"{outcome.upper()} · {error_class or 'sin error'} · lección verificada.",
                source="memoria",
                metadata={"episode_id": episode_id, "outcome": outcome, "error_class": error_class},
                started=run_started,
            )
            self._record_step(
                run_id=run_id,
                backend=backend,
                task_id=task_id,
                stage="learning",
                status="ok",
                title="Castigo aplicado al cerebro" if outcome == "fail" else "Refuerzo positivo aplicado al cerebro",
                detail=(
                    f"Riesgo {consultation.risk:.3f} → {brain.get('risk_after'):.3f} · "
                    f"{brain.get('changed_synapses', 0)} sinapsis modificadas · "
                    f"{len(brain.get('active_kc', []))} KC activas."
                    if backend == "C3"
                    else f"Episodio guardado en la memoria {backend}; esta condición no usa plasticidad KC→MBON."
                ),
                source=f"cerebro {backend}",
                metadata=brain,
                started=run_started,
            )
            if artifacts:
                self._record_step(
                    run_id=run_id,
                    backend=backend,
                    task_id=task_id,
                    stage="artifact",
                    status="ok",
                    title="Entregable disponible",
                    detail=", ".join(item["name"] for item in artifacts),
                    source="entorno",
                    metadata={"artifacts": artifacts},
                    started=run_started,
                )
            steps = list(reversed(client.memory.list_learning_steps(run_id=run_id, limit=200)))
            event = {
                "id": episode_id,
                "run_id": run_id,
                "task_id": task_id,
                "variant": variant,
                "plan_mode": plan_mode,
                "instruction": instruction,
                "simulated": simulated,
                "outcome": outcome,
                "error_class": error_class,
                "error_detail": error_detail,
                "remedy": remedy,
                "consult_ms": consult_ms,
                "risk": consultation.risk,
                "confidence": consultation.confidence,
                "advice": consultation.advice,
                "recommendation": "Plan seguro verificado" if plan_mode == "safe" else ("Reintentar con plan seguro" if consultation.risk >= 0.55 else "Plan arriesgado permitido"),
                "environment_passed": environment_passed,
                "environment_checks": environment_checks,
                "environment_metrics": environment_metrics,
                "environment_exception": environment_exception,
                "environment_notes": getattr(environment, "notes", remedy) if environment else remedy,
                "human_sample_required": bool(getattr(environment, "human_sample_required", False)) if environment else False,
                "runtime": runtime,
                "artifacts": artifacts,
                "steps": [step.to_dict() for step in steps],
                "learning_source": None if not learning_source else {
                    "id": learning_source["id"],
                    "provider": learning_source["provider"],
                    "model": learning_source["model"],
                    "rating": learning_source["rating"],
                },
                "brain": brain,
            }
            return {"event": event, "state": self.state(backend)}

    def sync_agent_lessons(self, backend: str = "C3") -> dict[str, Any]:
        """Enseña al Estudiante incidentes reales del agente y su corrección."""

        from estudiante.agent_lessons import AGENT_LESSONS
        from estudiante.protocol import Registro

        backend = backend.upper()
        if backend not in WEB_BACKENDS:
            raise ValueError("Backend no disponible")
        added = 0
        with self._run_lock:
            with self._lock:
                client = self.get(backend)
                for lesson in AGENT_LESSONS:
                    failure_action = ActionSignature(
                        lesson["tool"],
                        lesson["op"],
                        {
                            "lesson_id": lesson["id"],
                            "command": lesson["command"],
                            "error_class": lesson["error_class"],
                        },
                        lesson["tags"],
                    )
                    if client.memory.find_by_signature(failure_action):
                        continue
                    sync_id = f"agent-sync-{time.time_ns()}"
                    self._record_step(
                        run_id=sync_id,
                        backend=backend,
                        task_id="AGENT",
                        stage="agent",
                        status="error",
                        title=lesson["title"],
                        detail=f"{lesson['command']}\n{lesson['error_detail']}",
                        source="agente",
                        metadata={"lesson_id": lesson["id"], "error_class": lesson["error_class"]},
                    )
                    failure_id = client.record(
                        Registro(
                            task_id="AGENT",
                            action_signature=failure_action,
                            outcome="fail",
                            error_class=lesson["error_class"],
                            error_detail=lesson["error_detail"][:240],
                            cause_hypothesis=lesson["cause"],
                            verified_by_retry=True,
                            reward=-1.0,
                            master_tokens=0,
                        )
                    )
                    recovery_action = ActionSignature(
                        lesson["tool"],
                        lesson["op"],
                        {
                            "lesson_id": lesson["id"],
                            "fix": lesson["fix"],
                            "resolved_error_class": lesson["error_class"],
                        },
                        lesson["tags"] + ("verified_fix",),
                    )
                    recovery_id = client.record(
                        Registro(
                            task_id="AGENT",
                            action_signature=recovery_action,
                            outcome="ok",
                            error_class="",
                            error_detail="",
                            cause_hypothesis=lesson["fix"],
                            verified_by_retry=True,
                            reward=1.0,
                            master_tokens=0,
                        )
                    )
                    client.memory.attach_learning_steps(run_id=sync_id, episode_id=recovery_id)
                    self._record_step(
                        run_id=sync_id,
                        backend=backend,
                        task_id="AGENT",
                        stage="learning",
                        status="ok",
                        title="Lección del agente enseñada y verificada",
                        detail=f"Episodio de fallo #{failure_id} · corrección #{recovery_id}. {lesson['fix']}",
                        source="cerebro Estudiante",
                        metadata={"failure_episode": failure_id, "recovery_episode": recovery_id},
                    )
                    added += 1
                return {"added": added, "state": self.state(backend)}

    def demo(self, backend: str = "C3") -> list[dict[str, Any]]:
        steps = (
            ("T01", 1, "risky", "[DEMO] Enseñar un etiquetado demasiado amplio."),
            ("T01", 1, "safe", "[DEMO] Corregir con una regla verificada."),
            ("T01", 2, "risky", "[DEMO] Comprobar si se repite el error en una variante."),
            ("T01", 2, "safe", "[DEMO] Ejecutar el plan seguro recomendado."),
        )
        return [
            self.run(backend=backend, task_id=task_id, variant=variant, plan_mode=plan_mode, instruction=instruction)["event"]
            for task_id, variant, plan_mode, instruction in steps
        ]

    def correct(self, backend: str, episode_id: int, new_cause: str) -> dict[str, Any]:
        with self._lock:
            client = self.get(backend)
            correction = client.correct(episode_id, new_cause)
            return {"correction": {"episode_id": correction.episode_id, "new_cause": correction.new_cause}, "state": self.state(backend)}

    def reset(self, backend: str) -> None:
        with self._lock:
            backend = backend.upper()
            if backend not in WEB_BACKENDS:
                raise ValueError("Backend no disponible")
            client = self._clients.pop(backend, None)
            if client is not None:
                client.close()
            path = self._db_path(backend)
            if path.exists():
                path.unlink()
            workspace = self.workspace_dir / backend
            if workspace.exists():
                import shutil

                shutil.rmtree(workspace)

    @staticmethod
    def benchmark() -> dict[str, Any]:
        root = Path(__file__).resolve().parents[2]
        summary_path = root / "results" / "f6_summary.csv"
        decision_path = root / "results" / "f6_decision.json"
        summary = []
        if summary_path.is_file():
            import csv

            with summary_path.open(newline="", encoding="utf-8") as handle:
                summary = list(csv.DictReader(handle))
        decision = json.loads(decision_path.read_text(encoding="utf-8")) if decision_path.is_file() else {}
        return {"summary": summary, "decision": decision}

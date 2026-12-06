"""Servicio de la consola docente web del Estudiante."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from estudiante.api import Estudiante
from estudiante.browser_research import normalize_urls, research_query, validate_public_url
from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.cortical_hypothesis import observe as observe_cortical
from estudiante.master_llm import MasterNotConfigured, execute_master, load_config, save_config
from estudiante.memory import Episode
from estudiante.protocol import ActionSignature
from estudiante.tasks import run_task as run_environment_task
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

    def close(self) -> None:
        with self._lock:
            for client in self._clients.values():
                client.close()
            self._clients.clear()

    def _db_path(self, backend: str) -> Path:
        return self.db_dir / f"{backend.lower()}.sqlite"

    def submit_to_master(self, *, prompt: str, backend: str, task_id: str, variant: int = 1, plan_mode: str = "safe") -> dict[str, Any]:
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("Escribe un prompt antes de enviarlo al maestro")
        if backend.upper() not in WEB_BACKENDS:
            raise ValueError("Backend no disponible")
        if variant not in (1, 2, 3) or plan_mode not in ("safe", "risky"):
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
                for episode in episodes:
                    if episode.verified:
                        client.backend.record(episode)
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
        return {
            "id": "agente-maestro-blender",
            "available": image.is_file() and blend.is_file(),
            "image": f"/artifacts/MASTER/{task_id}/{task_id}_v1/cr7.png?t={int(image.stat().st_mtime)}" if image.is_file() else None,
            "blend": f"/artifacts/MASTER/{task_id}/{task_id}_v1/cr7.blend" if blend.is_file() else None,
            "metadata": metadata,
            "origin": "Edición procedural del agente maestro, ejecutada en Blender headless; no es la foto original.",
            "verification": {"passed": bool(metadata), "checks": {}, "metrics": {"objects": metadata.get("object_count"), "materials": len({material for row in metadata.get("rows", []) for material in row.get("materials", [])})}},
        }

    def _research_brain(self, client: Estudiante, episode_id: int) -> dict[str, Any]:
        episode = client.memory.get_episode(episode_id)
        if episode is None:
            return {}
        result: dict[str, Any] = {"episode_id": episode_id, "active_kc": [], "current_risk": None, "changed_synapses": None}
        if client.backend.name == "C3":
            core = client.backend.core
            neutral = LiteCore(LiteConfig(seed=0))
            result.update(
                {
                    "active_kc": core.active_kc(episode.features).tolist(),
                    "current_risk": float(1.0 - core.valence(episode.features)),
                    "changed_synapses": int((np.abs(core.mbon_weights - neutral.mbon_weights) > 1e-12).sum()),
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

    def state(self, backend: str) -> dict[str, Any]:
        with self._lock:
            client = self.get(backend)
            episodes = client.memory.list_episodes(limit=30)
            lessons = client.memory.list_lessons()[:30]
            runs = client.memory.list_runs()[-30:]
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
                "thor": self._avatar_status(backend.upper(), "T11", "thor"),
                "cr7": self._avatar_status(backend.upper(), "T12", "cr7"),
                "research": self._research_status(backend.upper()),
                "master": self.master_status(backend.upper()),
                "agent_master": self.agent_master_artifact(backend.upper()),
                "feedback": client.memory.list_feedback(limit=20),
            }

    def _thor_status(self, backend: str = "C3") -> dict[str, Any]:
        return self._avatar_status(backend, "T11", "thor")

    def _avatar_status(self, backend: str, task_id: str, stem: str) -> dict[str, Any]:
        base = self.workspace_dir / backend / task_id / f"{task_id}_v1"
        image = base / f"{stem}.png"
        blend = base / f"{stem}.blend"
        is_cr7 = task_id == "T12"
        metadata_path = base / f"{stem}.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        return {
            "available": image.is_file() and blend.is_file(),
            "image": f"/artifacts/{backend}/{task_id}/{task_id}_v1/{stem}.png?t={int(image.stat().st_mtime)}" if image.is_file() else None,
            "blend": f"/artifacts/{backend}/{task_id}/{task_id}_v1/{stem}.blend" if blend.is_file() else None,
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
            targets = normalize_urls(urls, instruction, limit=variant)
            params = {
                "targets": targets,
                "query": research_query(instruction)[:240],
                "max_pages": variant,
                "verification": "sha256+screenshot" if plan_mode == "safe" else "none",
                "variant": variant,
            }
            return spec, ActionSignature(spec.tool, spec.op, params, spec.context_tags + (f"v{variant}",))
        if task_id in ("T11", "T12"):
            spec = TaskSpec(**(THOR_TASK if task_id == "T11" else CR7_TASK))
            params = {**spec.risky_params, "detail": "high" if plan_mode == "safe" else "low", "variant": variant}
            return spec, ActionSignature(spec.tool, spec.op, params, spec.context_tags + (f"v{variant}",))
        if spec is None:
            raise ValueError("Tarea desconocida")
        return spec, safe_action(spec, variant) if plan_mode == "safe" else risky_action(spec, variant)

    def preview(self, *, backend: str, task_id: str, variant: int = 1, plan_mode: str = "safe", instruction: str = "", urls: list[str] | None = None) -> dict[str, Any]:
        if variant not in (1, 2, 3):
            raise ValueError("La variante debe ser 1, 2 o 3")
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
    ) -> dict[str, Any]:
        if variant not in (1, 2, 3):
            raise ValueError("La variante debe ser 1, 2 o 3")
        if plan_mode not in ("safe", "risky"):
            raise ValueError("El plan debe ser safe o risky")
        research_urls = normalize_urls(urls, instruction, limit=variant) if task_id == "T13" else None
        if research_urls and not allow_private:
            research_urls = [validate_public_url(url) for url in research_urls]
        with self._run_lock:
            with self._lock:
                client = self.get(backend)
                spec, action = self._action(task_id, variant, plan_mode, instruction=instruction, urls=research_urls)
                learning_source = client.memory.latest_master_run(task_id, rating=1) if task_id == "T12" else None
                if learning_source:
                    action = ActionSignature(
                        action.tool,
                        action.op,
                        {**action.params, "teacher_source": learning_source["id"]},
                        action.context_tags,
                    )
                started = time.perf_counter()
                consultation = client.consult(task_id, action)
                consult_ms = (time.perf_counter() - started) * 1000.0
            student_workspace = self.workspace_dir / backend.upper() / task_id
            environment = run_environment_task(
                task_id,
                variant=variant,
                workspace=student_workspace,
                urls=research_urls,
                instruction=instruction,
                allow_private=allow_private,
            )
            if learning_source and learning_source.get("script") and Path(learning_source["script"]).is_file():
                import shutil

                reference_dir = student_workspace / f"{task_id}_v{variant}"
                reference_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(learning_source["script"], reference_dir / "teacher_reference.py")
            simulated = plan_mode == "risky"
            if simulated:
                outcome = "fail"
                error_class = spec.error_class
                error_detail = "[SIMULADO] El docente inyectó un error para entrenar transferencia."
                reward = -1.0
                tokens = 180
            elif environment.passed:
                outcome = "ok"
                error_class = ""
                error_detail = ""
                reward = 1.0
                tokens = 120
            else:
                outcome = "fail"
                error_class = spec.error_class
                error_detail = "[REAL] El verificador del entorno detectó un fallo."
                reward = -1.0
                tokens = 180

            with self._lock:
                from estudiante.protocol import Registro

                episode_id = client.record(
                    Registro(
                        task_id=task_id,
                        action_signature=action,
                        outcome=outcome,
                        error_class=error_class,
                        error_detail=error_detail,
                        cause_hypothesis=instruction[:240] or f"Plan {plan_mode} para {task_id} v{variant}",
                        verified_by_retry=True,
                        reward=reward,
                        master_tokens=tokens,
                    )
                )
                prior = list(reversed(client.memory.list_episodes(limit=1000)))
                prior_failures = [
                    (episode.action_signature, episode.error_class)
                    for episode in prior
                    if episode.failed and episode.id != episode_id
                ]
                from bench.scenario import is_repeated_error

                repeated = int(outcome == "fail" and is_repeated_error(action, error_class, prior_failures))
                client.register_run(
                    run_id=f"web-{time.time_ns()}",
                    condition=backend.upper(),
                    task_id=task_id,
                    seed=variant,
                    success=int(outcome == "ok"),
                    attempts=1,
                    repeated_errors=repeated,
                    master_tokens=tokens,
                    consult_ms=consult_ms,
                )
                episode = client.memory.get_episode(episode_id)
                return {
                    "event": {
                        "id": episode_id,
                        "task_id": task_id,
                        "variant": variant,
                        "plan_mode": plan_mode,
                        "instruction": instruction,
                        "simulated": simulated,
                        "outcome": outcome,
                        "error_class": error_class,
                        "consult_ms": consult_ms,
                        "risk": consultation.risk,
                        "confidence": consultation.confidence,
                        "advice": consultation.advice,
                        "recommendation": "Plan seguro verificado" if plan_mode == "safe" else ("Reintentar con plan seguro" if consultation.risk >= 0.55 else "Plan arriesgado permitido"),
                        "environment_passed": environment.passed,
                        "environment_checks": environment.checks,
                        "environment_metrics": environment.metrics,
                        "environment_exception": environment.exception,
                        "learning_source": None if not learning_source else {
                            "id": learning_source["id"],
                            "provider": learning_source["provider"],
                            "model": learning_source["model"],
                            "rating": learning_source["rating"],
                        },
                        "brain": self._research_brain(client, episode_id) if task_id == "T13" else None,
                    },
                    "state": self.state(backend),
                }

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

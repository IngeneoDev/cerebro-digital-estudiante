"""Fachada pública del Estudiante: consult(), record(), ask(), correct()."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from estudiante.backends import BaseBackend, make_backend
from estudiante.core_lite import LiteConfig
from estudiante.memory import Memory
from estudiante.neuromod import NeuromodState
from estudiante.protocol import ActionSignature, Correccion, Duda, Registro, Respuesta


class Estudiante:
    def __init__(
        self,
        db_path: str | Path,
        *,
        backend: str | BaseBackend = "C0",
        spiking_core: Any | None = None,
        lite_config: LiteConfig | None = None,
    ) -> None:
        self.memory = Memory(db_path)
        self.backend = backend if isinstance(backend, BaseBackend) else make_backend(
            backend, spiking_core=spiking_core, lite_config=lite_config
        )
        self.neuromod = NeuromodState()
        self._last_risk: dict[str, float] = {}

    def close(self) -> None:
        self.memory.close()

    def _recent_failure_rate(self) -> float:
        episodes = self.memory.list_episodes(limit=20)
        if not episodes:
            return 0.0
        return sum(episode.failed for episode in episodes) / len(episodes)

    def consult(self, task_id: str, action_signature: ActionSignature) -> Respuesta:
        if not self.memory.task_exists(task_id):
            self.memory.add_task(task_id, family=action_signature.tool, variant=1)
        episodes = self.memory.list_episodes(limit=1000)
        result = self.backend.consult(action_signature, episodes)
        uncertainty = 1.0 - result.confidence
        novelty = 0.0 if any(episode.action_signature.canonical_json() == action_signature.canonical_json() for episode in episodes) else 1.0
        self.neuromod.update(
            reward=0.0,
            expected_risk=result.risk,
            recent_failure_rate=self._recent_failure_rate(),
            uncertainty=uncertainty,
            novelty=novelty,
        )
        self.memory.log_neuromod(self.neuromod.to_dict())
        self._last_risk[task_id] = result.risk
        return Respuesta(
            risk=result.risk,
            confidence=result.confidence,
            evidence=result.evidence,
            advice=result.advice,
        )

    def record(self, registro: Registro) -> int:
        if not self.memory.task_exists(registro.task_id):
            self.memory.add_task(registro.task_id, family=registro.action_signature.tool, variant=1)
        features = registro.action_signature.feature_vector()
        episode_id = self.memory.add_episode(registro, features)
        episode = self.memory.get_episode(episode_id)
        if episode is None:
            raise RuntimeError("No se pudo recuperar el episodio recién registrado")

        if registro.verified_by_retry:
            self.backend.record(episode)
            rule = registro.cause_hypothesis or registro.error_class or f"Lección verificada del episodio {episode_id}"
            self.memory.add_lesson([episode_id], rule=rule, status="verificada")
        else:
            rule = registro.cause_hypothesis or registro.error_class or f"Hipótesis del episodio {episode_id}"
            self.memory.add_lesson([episode_id], rule=rule, status="hipotesis")

        self.neuromod.update(
            reward=registro.reward,
            expected_risk=self._last_risk.get(registro.task_id, 0.5),
            recent_failure_rate=self._recent_failure_rate(),
            uncertainty=0.0,
            novelty=0.0,
        )
        self.memory.log_neuromod(self.neuromod.to_dict())
        return episode_id

    def ask(self, question: str, uncertainty: float) -> Duda:
        duda = Duda(question=question, uncertainty=uncertainty)
        self.neuromod.ach = max(self.neuromod.ach, uncertainty)
        self.memory.log_neuromod(self.neuromod.to_dict())
        return duda

    def correct(self, episode_id: int, new_cause: str) -> Correccion:
        if self.memory.get_episode(episode_id) is None:
            raise ValueError(f"Episodio inexistente: {episode_id}")
        self.memory.correct_episode(episode_id, new_cause)
        return Correccion(episode_id=episode_id, new_cause=new_cause)

    def register_run(
        self,
        *,
        run_id: str,
        condition: str,
        task_id: str,
        seed: int,
        success: int,
        attempts: int,
        repeated_errors: int,
        master_tokens: int,
        consult_ms: float,
    ) -> None:
        self.memory.add_run(
            run_id=run_id,
            condition=condition,
            task_id=task_id,
            seed=seed,
            success=success,
            attempts=attempts,
            repeated_errors=repeated_errors,
            master_tokens=master_tokens,
            consult_ms=consult_ms,
        )

"""Backends de consulta C0–C4 detrás de una interfaz común."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from sklearn.naive_bayes import BernoulliNB

from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.memory import Episode
from estudiante.protocol import ActionSignature


@dataclass(frozen=True)
class BackendResult:
    risk: float
    confidence: float
    evidence: list[int]
    advice: str
    backend: str


class BaseBackend(ABC):
    name: str

    @abstractmethod
    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        raise NotImplementedError

    @abstractmethod
    def record(self, episode: Episode) -> None:
        raise NotImplementedError


class MasterOnlyBackend(BaseBackend):
    name = "C0"

    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        return BackendResult(0.5, 0.0, [], "Sin memoria: evaluar la acción sin historial aprendido.", self.name)

    def record(self, episode: Episode) -> None:
        return None


class ExactEmbeddingBackend(BaseBackend):
    name = "C1"

    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        if not episodes:
            return BackendResult(0.5, 0.0, [], "No hay episodios verificados para esta firma.", self.name)
        canonical = action.canonical_json()
        exact = [episode for episode in episodes if episode.action_signature.canonical_json() == canonical]
        if exact:
            failures = sum(episode.failed for episode in exact)
            risk = (failures + 1.0) / (len(exact) + 2.0)
            confidence = min(1.0, len(exact) / 3.0)
            evidence = [episode.id for episode in exact[:5]]
            advice = "Coincidencia exacta: revisar causas antes de repetir la acción." if risk >= 0.6 else "Coincidencia exacta: proceder con verificación normal."
            return BackendResult(float(risk), confidence, evidence, advice, self.name)

        vector = action.feature_vector()
        similarities = np.asarray(
            [float(np.dot(vector, episode.features) / (np.linalg.norm(vector) * np.linalg.norm(episode.features) + 1e-12)) for episode in episodes]
        )
        order = np.argsort(similarities)[::-1][:5]
        selected = [episodes[index] for index in order if similarities[index] > 0]
        if not selected:
            return BackendResult(0.5, 0.0, [], "No hay episodios semejantes por embedding.", self.name)
        weights = np.asarray([max(0.0, float(similarities[index])) for index in order if similarities[index] > 0])
        failures = np.asarray([episode.failed for episode in selected], dtype=np.float64)
        risk = float(np.dot(weights, failures) / (weights.sum() + 1e-12))
        confidence = float(weights.max())
        evidence = [episode.id for episode in selected]
        advice = "Episodios semejantes sugieren riesgo alto; verificar la regla." if risk >= 0.6 else "Episodios semejantes no muestran riesgo alto."
        return BackendResult(risk, confidence, evidence, advice, self.name)

    def record(self, episode: Episode) -> None:
        return None


class NaiveBayesBackend(BaseBackend):
    name = "C2"

    def __init__(self) -> None:
        self._fallback = ExactEmbeddingBackend()

    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        verified = [episode for episode in episodes if episode.verified]
        labels = {episode.failed for episode in verified}
        if len(verified) < 4 or len(labels) < 2:
            result = self._fallback.consult(action, episodes)
            return BackendResult(result.risk, result.confidence, result.evidence, result.advice, self.name)
        features = np.vstack([episode.features for episode in verified])
        y = np.asarray([episode.failed for episode in verified], dtype=np.int32)
        model = BernoulliNB(alpha=1.0, binarize=0.0)
        model.fit(features, y)
        vector = action.feature_vector().reshape(1, -1)
        risk = float(model.predict_proba(vector)[0, 1])
        confidence = float(abs(risk - 0.5) * 2.0)
        evidence = [episode.id for episode in verified[-5:]]
        advice = "Naive Bayes estima riesgo alto; pedir verificación." if risk >= 0.6 else "Naive Bayes no detecta riesgo alto."
        return BackendResult(risk, confidence, evidence, advice, self.name)

    def record(self, episode: Episode) -> None:
        return None


class LiteBackend(BaseBackend):
    name = "C3"

    def __init__(self, config: LiteConfig | None = None) -> None:
        self.core = LiteCore(config)

    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        valence = self.core.valence(action.feature_vector())
        risk = float(1.0 - valence)
        evidence = [episode.id for episode in episodes[:5]]
        advice = "El núcleo lite aprendió una valencia negativa; evitar repetir sin verificación." if risk >= 0.6 else "El núcleo lite no muestra castigo fuerte para esta firma."
        return BackendResult(risk, 0.5, evidence, advice, self.name)

    def record(self, episode: Episode) -> None:
        if episode.verified and episode.reward < 0:
            self.core.punish(episode.action_signature.feature_vector(), compartment=0)
        elif episode.verified and episode.reward > 0:
            self.core.reinforce(episode.action_signature.feature_vector(), compartment=0)
        else:
            self.core.decay(100.0)

    def grow(self, new_kc: int, *, seed: int | None = None) -> dict[str, int]:
        return self.core.grow(new_kc, seed=seed)

    def set_sparsity(self, kc_per_pattern: int) -> None:
        self.core.set_sparsity(kc_per_pattern)


class SpikingBackend(BaseBackend):
    name = "C4"

    def __init__(self, core: Any) -> None:
        self.core = core

    def consult(self, action: ActionSignature, episodes: list[Episode]) -> BackendResult:
        calibrator = getattr(self.core, "calibrator", None)
        if calibrator is None:
            return BackendResult(0.5, 0.0, [episode.id for episode in episodes[:5]], "Núcleo spiking sin calibrar; respuesta neutral.", self.name)
        valence, result = self.core.valence(action.feature_vector())
        risk = float(1.0 - valence)
        evidence = [episode.id for episode in episodes[:5]]
        advice = "El núcleo spiking estima riesgo alto; verificar antes de actuar." if risk >= 0.6 else "El núcleo spiking no muestra riesgo alto."
        return BackendResult(risk, 0.5, evidence, advice, self.name)

    def record(self, episode: Episode) -> None:
        if episode.verified and episode.reward < 0:
            self.core.punish(episode.action_signature.feature_vector(), compartment=0)
        elif hasattr(self.core, "recover"):
            self.core.recover(100.0)


def make_backend(name: str, *, spiking_core: Any | None = None, lite_config: LiteConfig | None = None) -> BaseBackend:
    normalized = name.upper()
    if normalized == "C0":
        return MasterOnlyBackend()
    if normalized == "C1":
        return ExactEmbeddingBackend()
    if normalized == "C2":
        return NaiveBayesBackend()
    if normalized == "C3":
        return LiteBackend(lite_config)
    if normalized == "C4":
        if spiking_core is None:
            raise ValueError("C4 requiere una instancia de SpikingCore")
        return SpikingBackend(spiking_core)
    raise ValueError(f"Backend desconocido: {name}")

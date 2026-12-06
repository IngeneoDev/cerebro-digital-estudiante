"""Neuromoduladores de control del Estudiante (no son emociones)."""

from __future__ import annotations

from dataclasses import dataclass


def _clip01(value: float) -> float:
    return float(max(0.0, min(1.0, value)))


@dataclass
class NeuromodState:
    da: float = 0.0
    ht5: float = 0.0
    ne: float = 0.0
    ach: float = 0.0

    def update(
        self,
        *,
        reward: float,
        expected_risk: float,
        recent_failure_rate: float,
        uncertainty: float,
        novelty: float,
    ) -> None:
        prediction_error = float(reward) - (1.0 - float(expected_risk))
        self.da = _clip01(0.5 + 0.5 * prediction_error)
        self.ht5 = _clip01(0.8 * self.ht5 + 0.2 * recent_failure_rate)
        self.ne = _clip01(0.7 * self.ne + 0.3 * abs(prediction_error))
        self.ach = _clip01(0.7 * self.ach + 0.3 * max(uncertainty, novelty))

    def decay(self, factor: float = 0.98) -> None:
        self.da *= factor
        self.ht5 *= factor
        self.ne *= factor
        self.ach *= factor

    def to_dict(self) -> dict[str, float]:
        return {"da": self.da, "ht5": self.ht5, "ne": self.ne, "ach": self.ach}

    @property
    def plasticity_scale(self) -> float:
        return 0.5 + self.da

    @property
    def verification_required(self) -> bool:
        return self.ht5 >= 0.5

    @property
    def evidence_k(self) -> int:
        return 3 + int(round(4 * self.ne))

    @property
    def write_gain(self) -> float:
        return 0.5 + self.ach

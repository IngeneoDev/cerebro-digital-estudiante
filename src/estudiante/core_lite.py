"""Núcleo bio lite en NumPy: PN disperso → KC → MBON con plasticidad DAN."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class LiteConfig:
    n_pn: int = 256
    n_kc: int = 2000
    n_mbon: int = 16
    n_dan: int = 4
    kc_per_pattern: int = 8
    pn_per_kc: int = 16
    w0: float = 0.5
    eta: float = 0.6
    tau_kc_ms: float = 20.0
    tau_rec_ms: float = 5000.0
    temperature: float = 0.5
    seed: int = 0

    def __post_init__(self) -> None:
        positive = (
            self.n_pn,
            self.n_kc,
            self.n_mbon,
            self.n_dan,
            self.kc_per_pattern,
            self.pn_per_kc,
        )
        if any(value < 1 for value in positive):
            raise ValueError("Todos los tamaños deben ser >= 1")
        if self.kc_per_pattern > self.n_kc:
            raise ValueError("kc_per_pattern no puede exceder n_kc")
        if self.pn_per_kc > self.n_pn:
            raise ValueError("pn_per_kc no puede exceder n_pn")
        if self.w0 <= 0 or self.eta <= 0 or self.temperature <= 0:
            raise ValueError("w0, eta y temperature deben ser > 0")
        if self.tau_kc_ms <= 0 or self.tau_rec_ms <= 0:
            raise ValueError("Las constantes tau deben ser > 0")


class LiteCore:
    """Subcircuito simplificado con código KC disperso y olvido gradual.

    La valencia es una regresión logística fija sobre la tasa media de MBON.
    El sesgo se calibra para que el peso inicial ``w0`` produzca neutralidad
    (0,5) cuando se activa exactamente ``kc_per_pattern`` células. Los fallos
    verificados deprimen KC→MBON; los éxitos verificados aplican un refuerzo
    positivo más pequeño. El olvido retorna gradualmente a ``w0``.
    """

    def __init__(self, config: LiteConfig | None = None) -> None:
        self.config = config or LiteConfig()
        rng = np.random.default_rng(self.config.seed)
        cfg = self.config

        self.pn_to_kc = np.zeros((cfg.n_kc, cfg.n_pn), dtype=np.float32)
        for kc in range(cfg.n_kc):
            pn_indices = rng.choice(cfg.n_pn, size=cfg.pn_per_kc, replace=False)
            self.pn_to_kc[kc, pn_indices] = rng.uniform(0.5, 1.5, size=cfg.pn_per_kc)
        self.kc_bias = rng.normal(0.0, 0.05, size=cfg.n_kc).astype(np.float32)

        self.mbon_weights = np.full((cfg.n_mbon, cfg.n_kc), cfg.w0, dtype=np.float64)
        self.mbon_compartment = np.arange(cfg.n_mbon, dtype=np.int32) % cfg.n_dan
        self.kc_trace = np.zeros(cfg.n_kc, dtype=np.float64)
        self.dan_level = np.zeros(cfg.n_dan, dtype=np.float64)
        self._baseline_raw = cfg.w0 * cfg.kc_per_pattern

    @staticmethod
    def _sigmoid(value: float) -> float:
        value = float(np.clip(value, -60.0, 60.0))
        return 1.0 / (1.0 + np.exp(-value))

    def _validate_pattern(self, pattern: np.ndarray) -> np.ndarray:
        vector = np.asarray(pattern, dtype=np.float64)
        if vector.ndim != 1 or vector.size != self.config.n_pn:
            raise ValueError(f"El patrón debe tener forma ({self.config.n_pn},)")
        if not np.all(np.isfinite(vector)):
            raise ValueError("El patrón contiene valores no finitos")
        return vector

    def active_kc(self, pattern: np.ndarray) -> np.ndarray:
        """Devuelve los índices KC del código disperso top-k."""

        vector = self._validate_pattern(pattern)
        scores = self.pn_to_kc @ vector + self.kc_bias
        k = self.config.kc_per_pattern
        if k == scores.size:
            return np.arange(scores.size, dtype=np.int32)
        top = np.argpartition(scores, -k)[-k:]
        return np.sort(top.astype(np.int32, copy=False))

    def kc_code(self, pattern: np.ndarray) -> np.ndarray:
        code = np.zeros(self.config.n_kc, dtype=np.float64)
        code[self.active_kc(pattern)] = 1.0
        return code

    def _update_trace(self, active: np.ndarray, dt_ms: float) -> None:
        decay = np.exp(-dt_ms / self.config.tau_kc_ms)
        self.kc_trace *= decay
        self.kc_trace[active] = 1.0

    def raw_mbon_rate(self, pattern: np.ndarray) -> float:
        active = self.active_kc(pattern)
        return float(np.mean(self.mbon_weights[:, active].sum(axis=1)))

    def valence(self, pattern: np.ndarray) -> float:
        """Riesgo/valencia entre 0 y 1; 0,5 es neutral."""

        raw = self.raw_mbon_rate(pattern)
        return self._sigmoid((raw - self._baseline_raw) / self.config.temperature)

    def punish(self, pattern: np.ndarray, *, compartment: int | None = None, dt_ms: float = 1.0) -> float:
        """Inyecta DAN y deprime sinapsis KC→MBON de las KC activas."""

        active = self.active_kc(pattern)
        self._update_trace(active, dt_ms)
        if compartment is None:
            target_mbon = np.arange(self.config.n_mbon)
            dan_indices = np.arange(self.config.n_dan)
        else:
            if compartment < 0 or compartment >= self.config.n_dan:
                raise ValueError(f"Compartimento DAN fuera de rango: {compartment}")
            target_mbon = np.flatnonzero(self.mbon_compartment == compartment)
            dan_indices = np.asarray([compartment], dtype=np.int32)

        self.dan_level[dan_indices] = np.minimum(1.0, self.dan_level[dan_indices] + 1.0)
        dan = float(np.mean(self.dan_level[dan_indices]))
        trace = self.kc_trace[active]
        target_weights = self.mbon_weights[np.ix_(target_mbon, active)]
        target_weights *= 1.0 - self.config.eta * dan * trace
        self.mbon_weights[np.ix_(target_mbon, active)] = target_weights
        return self.valence(pattern)

    def reinforce(self, pattern: np.ndarray, *, compartment: int = 0, dt_ms: float = 1.0) -> float:
        """Potencia KC→MBON tras una recompensa verificada, con ganancia menor."""

        active = self.active_kc(pattern)
        self._update_trace(active, dt_ms)
        if compartment < 0 or compartment >= self.config.n_dan:
            raise ValueError("Compartimento DAN fuera de rango")
        target_mbon = np.flatnonzero(self.mbon_compartment == compartment)
        trace = self.kc_trace[active]
        target_weights = self.mbon_weights[np.ix_(target_mbon, active)]
        target_weights *= 1.0 + 0.5 * self.config.eta * trace
        self.mbon_weights[np.ix_(target_mbon, active)] = np.clip(target_weights, 0.01, 1.5)
        return self.valence(pattern)

    def grow(self, new_kc: int, *, seed: int | None = None) -> dict[str, int]:
        """Añade KC reales al núcleo conservando dispersión y pesos iniciales.

        La neurogénesis es una mutación de ingeniería, no una afirmación
        biológica. Las nuevas filas reciben conectividad PN dispersa y las
        columnas KC→MBON parten de ``w0``. El cambio es reproducible por semilla.
        """

        if int(new_kc) != new_kc or new_kc < 1 or new_kc > 4096:
            raise ValueError("new_kc debe ser un entero entre 1 y 4096")
        new_kc = int(new_kc)
        old_kc = self.config.n_kc
        rng = np.random.default_rng(self.config.seed + 1009 + old_kc if seed is None else seed)
        new_pn_to_kc = np.zeros((new_kc, self.config.n_pn), dtype=np.float32)
        for row in range(new_kc):
            indices = rng.choice(self.config.n_pn, size=self.config.pn_per_kc, replace=False)
            new_pn_to_kc[row, indices] = rng.uniform(0.5, 1.5, size=self.config.pn_per_kc)
        new_bias = rng.normal(0.0, 0.05, size=new_kc).astype(np.float32)
        new_mbon = np.full((self.config.n_mbon, new_kc), self.config.w0, dtype=np.float64)
        self.pn_to_kc = np.vstack([self.pn_to_kc, new_pn_to_kc])
        self.kc_bias = np.concatenate([self.kc_bias, new_bias])
        self.mbon_weights = np.hstack([self.mbon_weights, new_mbon])
        self.kc_trace = np.concatenate([self.kc_trace, np.zeros(new_kc, dtype=np.float64)])
        self.config = replace(self.config, n_kc=old_kc + new_kc)
        return {"old_kc": old_kc, "new_kc": new_kc, "total_kc": self.config.n_kc}

    def set_sparsity(self, kc_per_pattern: int) -> None:
        """Modifica la dispersidad del código KC dentro de límites seguros."""

        if int(kc_per_pattern) != kc_per_pattern or not 1 <= kc_per_pattern <= self.config.n_kc:
            raise ValueError("kc_per_pattern debe ser un entero válido")
        self.config = replace(self.config, kc_per_pattern=int(kc_per_pattern))
        self._baseline_raw = self.config.w0 * self.config.kc_per_pattern

    def decay(self, dt_ms: float) -> None:
        """Recuperación lenta hacia ``w0`` y decaimiento de DAN."""

        if dt_ms < 0:
            raise ValueError("dt_ms no puede ser negativo")
        weight_recovery = 1.0 - np.exp(-dt_ms / self.config.tau_rec_ms)
        self.mbon_weights += (self.config.w0 - self.mbon_weights) * weight_recovery
        self.kc_trace *= np.exp(-dt_ms / self.config.tau_kc_ms)
        self.dan_level *= np.exp(-dt_ms / self.config.tau_rec_ms)

    def reset_traces(self) -> None:
        self.kc_trace.fill(0.0)
        self.dan_level.fill(0.0)

    def snapshot(self) -> dict[str, float | int]:
        return {
            "n_pn": self.config.n_pn,
            "n_kc": self.config.n_kc,
            "n_mbon": self.config.n_mbon,
            "n_dan": self.config.n_dan,
            "kc_per_pattern": self.config.kc_per_pattern,
            "pn_per_kc": self.config.pn_per_kc,
            "eta": self.config.eta,
            "parameters": int(self.pn_to_kc.size + self.mbon_weights.size + self.kc_bias.size),
            "state_bytes": int(self.pn_to_kc.nbytes + self.mbon_weights.nbytes + self.kc_bias.nbytes + self.kc_trace.nbytes + self.dan_level.nbytes),
            "mean_weight": float(self.mbon_weights.mean()),
            "min_weight": float(self.mbon_weights.min()),
            "max_weight": float(self.mbon_weights.max()),
            "mean_dan": float(self.dan_level.mean()),
        }

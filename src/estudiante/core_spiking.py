"""Núcleo spiking del cuerpo fungiforme sobre conectividad FlyWire 630."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import numpy as np
from brian2 import Hz, Network, NeuronGroup, PoissonGroup, SpikeMonitor, Synapses, defaultclock, mV, ms, prefs
from sklearn.linear_model import LogisticRegression

from estudiante.fb_subcircuit import FBSubcircuit


@dataclass(frozen=True)
class SpikingConfig:
    duration_ms: float = 200.0
    dt_ms: float = 0.1
    max_pn_rate_hz: float = 150.0
    w_syn_mv: float = 0.275
    poisson_weight_mv: float = 68.75
    v0_mv: float = -52.0
    vth_mv: float = -45.0
    t_mbr_ms: float = 20.0
    tau_syn_ms: float = 5.0
    refractory_ms: float = 2.2
    delay_ms: float = 1.8
    tau_kc_ms: float = 20.0
    tau_dan_ms: float = 100.0
    tau_rec_ms: float = 5000.0
    eta: float = 0.6
    seed: int = 0
    codegen_target: str = "cython"

    def __post_init__(self) -> None:
        if self.duration_ms <= 0 or self.dt_ms <= 0 or self.max_pn_rate_hz <= 0:
            raise ValueError("duration, dt y max_pn_rate deben ser > 0")
        if self.eta <= 0 or self.tau_rec_ms <= 0:
            raise ValueError("eta y tau_rec deben ser > 0")


class SpikingCore:
    """Red PN→KC→MBON con DAN y plasticidad modulada por dopamina.

    La red se compila una vez con Cython runtime.  Cada consulta reinicia las
    variables neuronales, cambia las tasas Poisson de PN y ejecuta 200 ms.  Se
    conserva la vía canónica PN→KC, KC→MBON, DAN→MBON y feedback MBON→DAN; el
    subcircuito completo queda disponible en ``FBSubcircuit`` para inspección.
    La recuperación sin spikes usa la solución exacta de ``dw/dt`` para evitar
    simular 25 s de reloj cuando solo se quiere medir extinción.
    """

    def __init__(self, fb: FBSubcircuit, config: SpikingConfig | None = None) -> None:
        self.fb = fb
        self.config = config or SpikingConfig()
        self.calibrator: LogisticRegression | None = None
        self._compile_count = 0

        prefs.codegen.target = self.config.codegen_target
        defaultclock.dt = self.config.dt_ms * ms
        np.random.seed(self.config.seed)

        subgraph = fb.subgraph
        pn_set = set(fb.pn_indices.tolist())
        kc_set = set(fb.kc_indices.tolist())
        mbon_set = set(fb.mbon_indices.tolist())
        dan_set = set(fb.dan_indices.tolist())
        non_pn = [index for index in range(subgraph.n_neurons) if index not in pn_set]
        self._global_to_pn = {global_index: position for position, global_index in enumerate(fb.pn_indices)}
        self._global_to_main = {global_index: position for position, global_index in enumerate(non_pn)}
        self._pn_channel = np.arange(fb.pn_indices.size, dtype=np.int32) % 256

        self.pn = PoissonGroup(fb.pn_indices.size, rates=np.zeros(fb.pn_indices.size) * Hz)
        self.neurons = NeuronGroup(
            len(non_pn),
            model="""
                dv/dt = (v_0 - v + g) / t_mbr : volt (unless refractory)
                dg/dt = -g / tau_syn : volt (unless refractory)
                dkc_trace/dt = -kc_trace / tau_kc : 1
                ddan/dt = -dan / tau_dan : 1
                rfc : second
            """,
            method="linear",
            threshold="v > v_th",
            reset="v = v_rst; g = 0 * mV",
            refractory="rfc",
            namespace={
                "v_0": self.config.v0_mv * mV,
                "v_rst": self.config.v0_mv * mV,
                "v_th": self.config.vth_mv * mV,
                "t_mbr": self.config.t_mbr_ms * ms,
                "tau_syn": self.config.tau_syn_ms * ms,
                "tau_kc": self.config.tau_kc_ms * ms,
                "tau_dan": self.config.tau_dan_ms * ms,
            },
        )
        self._reset_neurons()

        pn_pre: list[int] = []
        pn_post: list[int] = []
        pn_weights: list[float] = []
        plastic_pre: list[int] = []
        plastic_post: list[int] = []
        plastic_weights: list[float] = []
        dan_pre: list[int] = []
        dan_post: list[int] = []
        dan_weights: list[float] = []
        simple_pre: list[int] = []
        simple_post: list[int] = []
        simple_weights: list[float] = []

        for pre, post, weight in zip(subgraph.pre, subgraph.post, subgraph.weights, strict=True):
            pre = int(pre)
            post = int(post)
            weight_mv = float(weight) * self.config.w_syn_mv
            if pre in pn_set and post in kc_set:
                pn_pre.append(self._global_to_pn[pre])
                pn_post.append(self._global_to_main[post])
                pn_weights.append(weight_mv)
            elif pre in kc_set and post in mbon_set:
                plastic_pre.append(self._global_to_main[pre])
                plastic_post.append(self._global_to_main[post])
                plastic_weights.append(weight_mv)
            elif pre in dan_set and post in mbon_set:
                dan_pre.append(self._global_to_main[pre])
                dan_post.append(self._global_to_main[post])
                dan_weights.append(weight_mv)
            elif pre in mbon_set and post in dan_set:
                simple_pre.append(self._global_to_main[pre])
                simple_post.append(self._global_to_main[post])
                simple_weights.append(weight_mv)

        self.pn_synapses = Synapses(
            self.pn,
            self.neurons,
            "w : volt",
            on_pre="g_post += w",
            delay=self.config.delay_ms * ms,
        )
        if pn_pre:
            self.pn_synapses.connect(i=np.asarray(pn_pre), j=np.asarray(pn_post))
            self.pn_synapses.w = np.asarray(pn_weights) * mV

        self.plastic_synapses = Synapses(
            self.neurons,
            self.neurons,
            model="""
                w0 : volt
                dw/dt = (w0 - w) / tau_rec : volt (clock-driven)
            """,
            on_pre="g_post += w; kc_trace_pre += 1; w -= eta * dan_post * kc_trace_pre * w",
            delay=self.config.delay_ms * ms,
            namespace={"tau_rec": self.config.tau_rec_ms * ms, "eta": self.config.eta},
        )
        if plastic_pre:
            self.plastic_synapses.connect(i=np.asarray(plastic_pre), j=np.asarray(plastic_post))
            initial = np.asarray(plastic_weights) * mV
            self.plastic_synapses.w0 = initial
            self.plastic_synapses.w = initial

        self.dan_synapses = Synapses(
            self.neurons,
            self.neurons,
            "w : volt",
            on_pre="g_post += w; dan_post += 1",
            delay=self.config.delay_ms * ms,
        )
        if dan_pre:
            self.dan_synapses.connect(i=np.asarray(dan_pre), j=np.asarray(dan_post))
            self.dan_synapses.w = np.asarray(dan_weights) * mV

        self.simple_synapses = Synapses(
            self.neurons,
            self.neurons,
            "w : volt",
            on_pre="g_post += w",
            delay=self.config.delay_ms * ms,
        )
        if simple_pre:
            self.simple_synapses.connect(i=np.asarray(simple_pre), j=np.asarray(simple_post))
            self.simple_synapses.w = np.asarray(simple_weights) * mV

        self._mbon_main = np.asarray([self._global_to_main[index] for index in fb.mbon_indices], dtype=np.int32)
        self._dan_main_by_compartment = {
            int(compartment): np.asarray(
                [self._global_to_main[index] for index in fb.dan_indices[fb.dan_compartment == compartment]],
                dtype=np.int32,
            )
            for compartment in range(fb.n_compartments)
        }
        self.spike_monitor = SpikeMonitor(self.neurons, record=self._mbon_main.tolist())
        self.network = Network(
            self.pn,
            self.neurons,
            self.pn_synapses,
            self.plastic_synapses,
            self.dan_synapses,
            self.simple_synapses,
            self.spike_monitor,
        )

    def _reset_neurons(self) -> None:
        self.neurons.v = self.config.v0_mv * mV
        self.neurons.g = 0 * mV
        self.neurons.rfc = self.config.refractory_ms * ms
        self.neurons.kc_trace = 0.0
        self.neurons.dan = 0.0

    def _rates_from_pattern(self, pattern: np.ndarray) -> np.ndarray:
        vector = np.asarray(pattern, dtype=np.float64)
        if vector.shape != (256,):
            raise ValueError("El patrón debe tener 256 canales PN")
        values = np.abs(vector)
        maximum = float(values.max()) if values.size else 0.0
        if maximum > 0:
            values = values / maximum
        return values[self._pn_channel] * self.config.max_pn_rate_hz

    def run_query(self, pattern: np.ndarray, *, dan_compartment: int | None = None) -> dict[str, Any]:
        """Ejecuta una consulta y devuelve tasa MBON, latencia y conteos."""

        self._reset_neurons()
        self.pn.rates = self._rates_from_pattern(pattern) * Hz
        if dan_compartment is not None:
            if dan_compartment not in self._dan_main_by_compartment:
                raise ValueError(f"Compartimento DAN fuera de rango: {dan_compartment}")
            self.neurons.v[self._dan_main_by_compartment[dan_compartment]] = -40.0 * mV

        before = np.asarray(self.spike_monitor.count, dtype=np.int64).copy()
        start = time.perf_counter()
        self.network.run(self.config.duration_ms * ms)
        wall_ms = (time.perf_counter() - start) * 1000.0
        after = np.asarray(self.spike_monitor.count, dtype=np.int64)
        counts = (after - before)[self._mbon_main]
        duration_s = self.config.duration_ms / 1000.0
        self._compile_count += 1
        return {
            "mbon_population_hz": float(counts.sum() / duration_s),
            "mbon_mean_hz": float(counts.mean() / duration_s),
            "mbon_counts": counts,
            "wall_ms": wall_ms,
        }

    def query(self, pattern: np.ndarray) -> dict[str, Any]:
        return self.run_query(pattern)

    def punish(self, pattern: np.ndarray, compartment: int) -> dict[str, Any]:
        return self.run_query(pattern, dan_compartment=compartment)

    def recover(self, duration_ms: float) -> None:
        """Aplica la solución exacta de recuperación sin actividad spikes."""

        if duration_ms < 0:
            raise ValueError("duration_ms no puede ser negativo")
        factor = np.exp(-duration_ms / self.config.tau_rec_ms)
        self.plastic_synapses.w = self.plastic_synapses.w0 + (self.plastic_synapses.w - self.plastic_synapses.w0) * factor

    def calibrate(self, samples: list[tuple[float, int]]) -> None:
        if len({label for _, label in samples}) < 2:
            raise ValueError("La calibración requiere clases neutral y castigada")
        features = np.asarray([[rate] for rate, _ in samples], dtype=np.float64)
        labels = np.asarray([label for _, label in samples], dtype=np.int32)
        self.calibrator = LogisticRegression(C=0.001, class_weight="balanced", random_state=self.config.seed)
        self.calibrator.fit(features, labels)

    def anchor_neutral(self, mbon_population_hz: float) -> None:
        """Ajusta el intercepto para que la tasa neutral de referencia dé 0,5."""

        if self.calibrator is None:
            raise RuntimeError("Debe calibrarse antes de anclar la neutralidad")
        self.calibrator.intercept_ -= float(self.calibrator.decision_function([[mbon_population_hz]])[0])

    def valence_from_rate(self, mbon_population_hz: float) -> float:
        if self.calibrator is None:
            raise RuntimeError("Debe calibrarse la regresión logística antes de leer valencia")
        risk = float(self.calibrator.predict_proba([[mbon_population_hz]])[0, 1])
        return 1.0 - risk

    def valence(self, pattern: np.ndarray) -> tuple[float, dict[str, Any]]:
        result = self.query(pattern)
        return self.valence_from_rate(result["mbon_population_hz"]), result

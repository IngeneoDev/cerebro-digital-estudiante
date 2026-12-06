"""Reproduce cualitativamente el ejemplo de activación de Shiu et al.

El modelo completo (127.400 neuronas, 14,7 M de sinapsis) excede la memoria
disponible en este entorno.  Este benchmark usa el subcircuito inducido de dos
saltos alrededor de las 21 neuronas azucareras del notebook y de MN9, conserva
las ecuaciones y pesos originales, y compara control, activación y
silenciamiento.  El alcance reducido se declara en cada CSV de resultados.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import brian2
import numpy as np
from brian2 import Hz, mV, Network, NeuronGroup, PoissonInput, SpikeMonitor, Synapses, ms, set_device

from estudiante.flywire import extract_subgraph


SUGAR_IDS = [
    720575940624963786,
    720575940630233916,
    720575940637568838,
    720575940638202345,
    720575940617000768,
    720575940630797113,
    720575940632889389,
    720575940621754367,
    720575940621502051,
    720575940640649691,
    720575940639332736,
    720575940616885538,
    720575940639198653,
    720575940620900446,
    720575940617937543,
    720575940632425919,
    720575940633143833,
    720575940612670570,
    720575940628853239,
    720575940629176663,
    720575940611875570,
]
MN9_ID = 720575940660219265
DEFAULT_COMPLETENESS = "2023_03_23_completeness_630_final.csv"
DEFAULT_CONNECTIVITY = "2023_03_23_connectivity_630_final.parquet"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_condition(args: argparse.Namespace) -> dict[str, object]:
    data_dir = Path(args.data_dir)
    completeness = data_dir / DEFAULT_COMPLETENESS
    connectivity = data_dir / DEFAULT_CONNECTIVITY
    for path in (completeness, connectivity):
        if not path.is_file():
            raise FileNotFoundError(path)

    subgraph = extract_subgraph(
        completeness,
        connectivity,
        [*SUGAR_IDS, MN9_ID],
        hops=args.hops,
    )
    if subgraph.mn9_index is None:
        raise RuntimeError("MN9 no quedó incluido en el subcircuito")

    id_to_local = {int(fid): i for i, fid in enumerate(subgraph.flywire_ids)}
    sugar_local = np.asarray([id_to_local[fid] for fid in SUGAR_IDS], dtype=np.int32)
    mn9_local = int(subgraph.mn9_index)

    np.random.seed(args.seed)
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    with tempfile.TemporaryDirectory(prefix="estudiante_f1_") as build_dir:
        set_device("cpp_standalone", directory=build_dir, build_on_run=True)
        neurons = NeuronGroup(
            subgraph.n_neurons,
            model="""
                dv/dt = (v_0 - v + g) / t_mbr : volt (unless refractory)
                dg/dt = -g / tau : volt (unless refractory)
                rfc : second
            """,
            method="linear",
            threshold="v > v_th",
            reset="v = v_rst; g = 0 * mV",
            refractory="rfc",
            namespace={
                "v_0": -52 * mV,
                "v_rst": -52 * mV,
                "v_th": -45 * mV,
                "t_mbr": 20 * ms,
                "tau": 5 * ms,
            },
        )
        neurons.v = -52 * mV
        neurons.g = 0 * mV
        neurons.rfc = 2.2 * ms

        synapses = Synapses(
            neurons,
            neurons,
            "w : volt",
            on_pre="g += w",
            delay=1.8 * ms,
        )
        synapses.connect(i=subgraph.pre, j=subgraph.post)
        synapses.w = subgraph.weights * 0.275 * mV

        silence_id = None
        if args.condition == "silenced":
            if args.silence_flywire_id is None:
                raise ValueError("La condición silenced requiere --silence-flywire-id")
            silence_id = int(args.silence_flywire_id)
            if silence_id not in id_to_local:
                raise ValueError(f"La neurona a silenciar no está en el subcircuito: {silence_id}")
            silence_local = id_to_local[silence_id]
            synapses.w[f"i == {silence_local}"] = 0 * mV

        poisson_inputs = []
        if args.condition in {"activation", "silenced"}:
            for local in sugar_local:
                poisson_inputs.append(
                    PoissonInput(
                        target=neurons[int(local)],
                        target_var="v",
                        N=1,
                        rate=args.rate_hz * Hz,
                        weight=0.275 * mV * 250,
                    )
                )
                neurons.rfc[int(local)] = 0 * ms

        spike_monitor = SpikeMonitor(neurons)
        network = Network(neurons, synapses, spike_monitor, *poisson_inputs)
        network.run(args.duration_ms * ms)

        counts = np.asarray(spike_monitor.count, dtype=np.int64)
        total_spikes = int(spike_monitor.num_spikes)
        sugar_counts = counts[sugar_local]
        duration_s = args.duration_ms / 1000.0
        sugar_rates = sugar_counts / duration_s
        mn9_rate = float(counts[mn9_local] / duration_s)
        top_position = int(np.argmax(sugar_rates))
        top_sugar_id = int(SUGAR_IDS[top_position])
        top_sugar_rate = float(sugar_rates[top_position])

    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    row: dict[str, object] = {
        "condition": args.condition,
        "duration_ms": args.duration_ms,
        "hops": args.hops,
        "neurons": subgraph.n_neurons,
        "synapses": subgraph.n_synapses,
        "activated_neurons": len(SUGAR_IDS) if args.condition in {"activation", "silenced"} else 0,
        "silenced_flywire_id": "" if silence_id is None else silence_id,
        "total_spikes": total_spikes,
        "sugar_mean_hz": f"{float(sugar_rates.mean()):.9f}",
        "sugar_max_hz": f"{top_sugar_rate:.9f}",
        "top_sugar_flywire_id": top_sugar_id,
        "mn9_hz": f"{mn9_rate:.9f}",
        "wall_seconds": f"{wall_seconds:.9f}",
        "cpu_seconds": f"{cpu_seconds:.9f}",
        "cpu_seconds_per_simulated_second": f"{cpu_seconds / duration_s:.9f}",
        "seed": args.seed,
        "rate_hz": args.rate_hz,
        "brian2": brian2.__version__,
        "completeness_sha256": sha256(completeness),
        "connectivity_sha256": sha256(connectivity),
        "scope": "2-hop induced subcircuit around 21 sugar neurons and MN9; original Shiu equations and weights",
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    neuron_output = output.with_name(output.stem + "_neurons.csv")
    with neuron_output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["flywire_id", "spikes", "rate_hz"])
        for fid, count in zip(subgraph.flywire_ids, counts, strict=True):
            writer.writerow([int(fid), int(count), f"{int(count) / duration_s:.9f}"])

    print(json.dumps(row, ensure_ascii=False, sort_keys=True))
    return row


def verify(output_dir: Path) -> bool:
    def read(condition: str) -> dict[str, str]:
        with (output_dir / f"f1_shiu_{condition}.csv").open(newline="", encoding="utf-8") as handle:
            return next(csv.DictReader(handle))

    control = read("control")
    activation = read("activation")
    silenced = [read(f"silenced_{rank}") for rank in range(1, 4)]
    activation_mn9 = float(activation["mn9_hz"])
    silenced_rates = [float(row["mn9_hz"]) for row in silenced]
    checks = [
        (
            "activation_increases_sugar_rate",
            float(activation["sugar_mean_hz"]) > float(control["sugar_mean_hz"]),
            float(activation["sugar_mean_hz"]),
            float(control["sugar_mean_hz"]),
        ),
        (
            "activation_increases_mn9_rate",
            activation_mn9 > float(control["mn9_hz"]),
            activation_mn9,
            float(control["mn9_hz"]),
        ),
        (
            "silencing_any_top3_sugar_reduces_mn9_rate",
            min(silenced_rates) < activation_mn9,
            min(silenced_rates),
            activation_mn9,
        ),
    ]
    verification_path = output_dir / "f1_verification.csv"
    with verification_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["check", "observed", "reference", "passed"])
        for name, passed, observed, reference in checks:
            writer.writerow([name, f"{observed:.9f}", f"{reference:.9f}", int(passed)])
        for rank, row in enumerate(silenced, start=1):
            writer.writerow(
                [
                    f"silenced_top{rank}_mn9_hz",
                    row["mn9_hz"],
                    row["silenced_flywire_id"],
                    "",
                ]
            )
    for name, passed, observed, reference in checks:
        print(f"{name}: {'PASS' if passed else 'FAIL'} observed={observed:.6f} reference={reference:.6f}")
    return all(passed for _, passed, _, _ in checks)


def run_all(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    base = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--data-dir",
        args.data_dir,
        "--duration-ms",
        str(args.duration_ms),
        "--hops",
        str(args.hops),
        "--rate-hz",
        str(args.rate_hz),
        "--seed",
        str(args.seed),
    ]
    for condition in ("control", "activation"):
        subprocess.run(
            [
                *base,
                "--condition",
                condition,
                "--output",
                str(output_dir / f"f1_shiu_{condition}.csv"),
            ],
            check=True,
            env=os.environ.copy(),
        )

    sugar_set = set(SUGAR_IDS)
    neuron_rates: list[tuple[float, int]] = []
    with (output_dir / "f1_shiu_activation_neurons.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            flywire_id = int(row["flywire_id"])
            if flywire_id in sugar_set:
                neuron_rates.append((float(row["rate_hz"]), flywire_id))
    top_three = [flywire_id for _, flywire_id in sorted(neuron_rates, reverse=True)[:3]]
    if len(top_three) != 3:
        raise RuntimeError("No se encontraron 3 neuronas azucareras para el silenciamiento del notebook")

    for rank, flywire_id in enumerate(top_three, start=1):
        subprocess.run(
            [
                *base,
                "--condition",
                "silenced",
                "--silence-flywire-id",
                str(flywire_id),
                "--output",
                str(output_dir / f"f1_shiu_silenced_{rank}.csv"),
            ],
            check=True,
            env=os.environ.copy(),
        )
    return 0 if verify(output_dir) else 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", choices=["all", "control", "activation", "silenced"], default="all")
    parser.add_argument("--data-dir", default="data/shiu_model")
    parser.add_argument("--output-dir", default="results")
    parser.add_argument("--output")
    parser.add_argument("--duration-ms", type=int, default=200)
    parser.add_argument("--hops", type=int, default=2)
    parser.add_argument("--rate-hz", type=float, default=150.0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--silence-flywire-id", type=int)
    args = parser.parse_args()
    if args.condition != "all" and not args.output:
        parser.error("--output es obligatorio para una condición individual")
    if args.duration_ms < 1:
        parser.error("--duration-ms debe ser >= 1")
    return args


def main() -> None:
    args = parse_args()
    if args.condition == "all":
        raise SystemExit(run_all(args))
    run_condition(args)


if __name__ == "__main__":
    main()

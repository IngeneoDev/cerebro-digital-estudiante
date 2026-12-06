"""Minimal CPU Brian2 smoke test with C++ code generation.

Writes one CSV row with measured wall time and simulated time. No result is
hard-coded; the file is produced only after the network runs successfully.
"""
from __future__ import annotations

import argparse
import csv
import platform
import tempfile
import time
from pathlib import Path

import brian2
from brian2 import NeuronGroup, SpikeMonitor, StateMonitor, ms, prefs, run, set_device


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("results/f0_brian2.csv"))
    args = parser.parse_args()
    prefs.codegen.target = "cpp"
    with tempfile.TemporaryDirectory(prefix="estudiante_brian2_") as build_dir:
        set_device("cpp_standalone", directory=build_dir, build_on_run=True)
        group = NeuronGroup(1, "dv/dt = -v/(10*ms) : 1", threshold="v > 1", reset="v = 0", method="euler")
        group.v = 1.2
        spikes = SpikeMonitor(group)
        voltage = StateMonitor(group, "v", record=[0])
        start = time.perf_counter()
        run(1 * ms)
        elapsed = time.perf_counter() - start
        count = int(spikes.num_spikes)
    if count < 1:
        raise RuntimeError("Brian2 smoke network did not spike")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["python", "brian2", "codegen_target", "simulated_seconds", "wall_seconds", "spikes"])
        writer.writerow([platform.python_version(), brian2.__version__, "cpp_standalone", 0.001, f"{elapsed:.9f}", count])
    print(f"BRIAN2_OK spikes={count} wall_seconds={elapsed:.6f} target=cpp_standalone")


if __name__ == "__main__":
    main()

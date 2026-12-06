#!/usr/bin/env python3
"""Reproducible F0 environment benchmark. Writes only measured values."""
from __future__ import annotations

import argparse
import csv
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

import brian2
import joblib
import matplotlib
import numpy
import pandas
import pyarrow
import pytest
import sklearn


def run(cmd: list[str]) -> tuple[str, float]:
    start = time.perf_counter()
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return result.stdout.strip(), time.perf_counter() - start


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("results/f0_environment.csv"))
    args = parser.parse_args()
    blender = shutil.which("blender")
    if not blender:
        raise RuntimeError("Blender executable not found")
    blender_out, blender_seconds = run([blender, "-b", "--factory-startup", "--python-expr", "import bpy; print('BLENDER_OK', bpy.app.version_string)"])
    gpp = shutil.which("g++")
    rows = [
        ("python", platform.python_version(), ""),
        ("platform", platform.platform(), ""),
        ("cpu_count", os.cpu_count() or 0, ""),
        ("numpy", numpy.__version__, ""),
        ("scikit_learn", sklearn.__version__, ""),
        ("pytest", pytest.__version__, ""),
        ("brian2", brian2.__version__, ""),
        ("pandas", pandas.__version__, ""),
        ("pyarrow", pyarrow.__version__, ""),
        ("joblib", joblib.__version__, ""),
        ("matplotlib", matplotlib.__version__, ""),
        ("gxx", gpp or "missing", ""),
        ("blender_headless_seconds", f"{blender_seconds:.9f}", blender_out.replace("\n", " | ")),
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value", "detail"])
        writer.writerows(rows)
    print(f"WROTE {args.output} rows={len(rows)}")


if __name__ == "__main__":
    main()

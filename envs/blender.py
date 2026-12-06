"""Ejecutor headless de Blender para tareas T4–T7."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


class BlenderEnvironment:
    def __init__(self, workspace: str | Path) -> None:
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.executable = shutil.which("blender")
        if not self.executable:
            raise RuntimeError("Blender no está instalado")

    def execute(self, script: str, *, output_json: str | Path, timeout: int = 120) -> dict[str, Any]:
        output = Path(output_json)
        output.parent.mkdir(parents=True, exist_ok=True)
        script_path = self.workspace / "blender_task.py"
        script_path.write_text(script, encoding="utf-8")
        result = subprocess.run(
            [self.executable, "-b", "--factory-startup", "--python", str(script_path)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Blender falló\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
        if not output.is_file():
            raise RuntimeError("El script de Blender no produjo el JSON de resultados")
        return json.loads(output.read_text(encoding="utf-8"))

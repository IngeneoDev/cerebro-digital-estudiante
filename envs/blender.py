"""Ejecutor headless de Blender para tareas T4–T7, T11 y T12."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from estudiante.errors import OperationalError
from estudiante.trace import emit_step


class BlenderEnvironment:
    def __init__(self, workspace: str | Path) -> None:
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.executable = shutil.which("blender")
        if not self.executable:
            raise OperationalError(
                "blender_not_installed",
                "Blender no está instalado o no está en el PATH.",
                "Instalar Blender o añadirlo al PATH antes de ejecutar tareas 3D.",
                dependency="blender",
            )

    def execute(self, script: str, *, output_json: str | Path, timeout: int = 120) -> dict[str, Any]:
        output = Path(output_json)
        output.parent.mkdir(parents=True, exist_ok=True)
        script_path = self.workspace / "blender_task.py"
        script_path.write_text(script, encoding="utf-8")
        command = [self.executable, "-b", "--factory-startup", "--python", str(script_path)]
        started = time.perf_counter()
        emit_step(
            "command",
            "running",
            "Ejecutando Blender headless",
            detail=" ".join(command),
            source="Blender",
            metadata={"command": command, "timeout_seconds": timeout},
            started=started,
        )
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except FileNotFoundError as error:
            emit_step(
                "command",
                "error",
                "No se encontró el ejecutable de Blender",
                detail=str(error),
                source="Blender",
                started=started,
            )
            raise OperationalError(
                "command_not_found",
                f"No se encontró el ejecutable: {self.executable}",
                "Comprobar el PATH e reinstalar Blender.",
                command=self.executable,
            ) from error
        except subprocess.TimeoutExpired as error:
            emit_step(
                "command",
                "error",
                "Blender superó el tiempo límite",
                detail=f"Tiempo límite: {timeout} s.",
                source="Blender",
                started=started,
            )
            raise OperationalError(
                "command_timeout",
                f"Blender superó el tiempo límite de {timeout} s.",
                "Revisar la carga de CPU y reducir samples o complejidad de la escena.",
                timeout_seconds=timeout,
            ) from error
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        stdout_tail = (result.stdout or "")[-1200:]
        stderr_tail = (result.stderr or "")[-1200:]
        if result.returncode != 0:
            detail = f"returncode={result.returncode}\nSTDOUT: {stdout_tail}\nSTDERR: {stderr_tail}"
            emit_step(
                "command",
                "error",
                "Blender terminó con error",
                detail=detail[-2000:],
                source="Blender",
                metadata={"returncode": result.returncode, "elapsed_ms": elapsed},
                started=started,
            )
            raise OperationalError(
                "blender_command_failed",
                f"Blender devolvió returncode={result.returncode}: {stderr_tail or stdout_tail}"[:220],
                "Revisar STDERR del comando Blender y corregir el script de la escena.",
                returncode=result.returncode,
            )
        if not output.is_file():
            emit_step(
                "command",
                "error",
                "Blender no produjo el JSON esperado",
                detail=str(output),
                source="Blender",
                started=started,
            )
            raise OperationalError(
                "invalid_tool_output",
                "El script de Blender no produjo el JSON de resultados.",
                "Revisar que el script escriba el JSON en la ruta esperada.",
                output=str(output),
            )
        emit_step(
            "command",
            "ok",
            "Blender terminó correctamente",
            detail=f"returncode=0 · {elapsed} ms · {output.name}",
            source="Blender",
            metadata={"returncode": 0, "elapsed_ms": elapsed, "output": str(output)},
            started=started,
        )
        return json.loads(output.read_text(encoding="utf-8"))

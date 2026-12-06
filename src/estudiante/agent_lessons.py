"""Lecciones operativas reales del agente, convertidas en episodios enseñables."""

from __future__ import annotations

from typing import Any


AGENT_LESSONS: list[dict[str, Any]] = [
    {
        "id": "render-blender-xz-2026-12",
        "title": "Blender no se pudo descomprimir en Render",
        "tool": "deployment.docker",
        "op": "extract_blender",
        "command": "tar -xJf /tmp/blender.tar.xz --strip-components=1 -C /opt/blender",
        "error_class": "command_not_found",
        "error_detail": "[AGENTE_REAL] tar (child): xz: Cannot exec: No such file or directory",
        "cause": "La etapa blender-builder intentaba descomprimir .tar.xz sin instalar xz-utils.",
        "fix": "Instalar xz-utils en la misma etapa antes de ejecutar tar -xJf.",
        "tags": ("render", "docker", "blender", "command", "dependency"),
    },
    {
        "id": "render-debian13-packages-2026-12",
        "title": "Render no encontró paquetes nativos de Debian 13",
        "tool": "deployment.docker",
        "op": "install_native_dependencies",
        "command": "apt-get install -y --no-install-recommends libxrandr6 libglib2.0-0 libasound2",
        "error_class": "package_not_found",
        "error_detail": "[AGENTE_REAL] E: Unable to locate package libxrandr6",
        "cause": "Los nombres usados no correspondían a Debian 13: libxrandr2 y variantes t64.",
        "fix": "Usar libxrandr2, libglib2.0-0t64, libatk1.0-0t64, libatk-bridge2.0-0t64, libcups2t64 y libasound2t64.",
        "tags": ("render", "docker", "debian13", "apt", "dependency"),
    },
    {
        "id": "render-t12-cpu-timeout-2026-12",
        "title": "T12 superó el tiempo de render en la CPU de Render",
        "tool": "blender.cr7",
        "op": "build_footballer",
        "command": "blender -b --factory-startup --python blender_task.py",
        "error_class": "command_timeout",
        "error_detail": "[AGENTE_REAL] Blender superó el tiempo límite de 180 s con 48 samples.",
        "cause": "La CPU gratuita de Render no completó 48 samples de Cycles dentro de 180 s.",
        "fix": "Reducir T12 a 16 samples; render local verificado en 10,71 s con paleta 0,8503 y 12/12 checks.",
        "tags": ("render", "blender", "headless", "clone3d", "football", "cpu", "timeout"),
    },
]

"""Clasificación de errores operativos para que el cerebro aprenda causas."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OperationalErrorInfo:
    error_class: str
    detail: str
    remedy: str
    metadata: dict[str, Any]


class OperationalError(RuntimeError):
    def __init__(self, error_class: str, detail: str, remedy: str, **metadata: Any) -> None:
        super().__init__(detail)
        self.info = OperationalErrorInfo(error_class, detail, remedy, metadata)


def _compact(value: Any, limit: int = 220) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def classify_exception(error: BaseException | str) -> OperationalErrorInfo:
    """Convierte una excepción real en una clase estable y una causa enseñable."""

    if isinstance(error, OperationalError):
        return error.info
    text = _compact(error)
    lowered = text.lower()
    error_type = type(error).__name__ if isinstance(error, BaseException) else "Error"

    if "playwright" in lowered and ("no module named" in lowered or "no está instalado" in lowered or "not installed" in lowered):
        return OperationalErrorInfo(
            "playwright_not_installed",
            f"[REAL] {error_type}: {text}",
            "Instalar Playwright y su Chromium antes de ejecutar T13: playwright install --with-deps chromium.",
            {"dependency": "playwright"},
        )
    if "chromium" in lowered and ("executable doesn't exist" in lowered or "no such file" in lowered or "not installed" in lowered or "missing" in lowered):
        return OperationalErrorInfo(
            "chromium_not_installed",
            f"[REAL] {error_type}: {text}",
            "Instalar el navegador de Playwright: playwright install chromium; comprobar PLAYWRIGHT_BROWSERS_PATH.",
            {"dependency": "chromium"},
        )
    if "blender" in lowered and ("no está instalado" in lowered or "not installed" in lowered or "no such file" in lowered):
        return OperationalErrorInfo(
            "blender_not_installed",
            f"[REAL] {error_type}: {text}",
            "Instalar Blender o añadirlo al PATH antes de ejecutar tareas 3D.",
            {"dependency": "blender"},
        )
    if isinstance(error, FileNotFoundError):
        return OperationalErrorInfo(
            "command_not_found",
            f"[REAL] FileNotFoundError: {text}",
            "Comprobar el ejecutable y el PATH; instalar la dependencia que falta.",
            {"command": str(getattr(error, "filename", "") or "")},
        )
    if isinstance(error, subprocess.TimeoutExpired):
        return OperationalErrorInfo(
            "command_timeout",
            f"[REAL] TimeoutExpired: {text}",
            "Revisar el tiempo límite y el rendimiento de CPU; repetir con una tarea más ligera.",
            {"timeout_seconds": getattr(error, "timeout", None)},
        )
    if isinstance(error, socket_gaierror_type()):
        return OperationalErrorInfo(
            "dns_resolution_failed",
            f"[REAL] socket.gaierror: {text}",
            "Comprobar DNS y el dominio; no confundirlo con un fallo del cerebro.",
            {"stage": "network"},
        )
    if "tiempo de espera" in lowered or "timeout" in lowered or "timed out" in lowered:
        return OperationalErrorInfo(
            "browser_timeout",
            f"[REAL] {error_type}: {text}",
            "Reintentar la página o aumentar el tiempo límite de navegación.",
            {"stage": "browser"},
        )
    if "privada" in lowered or ("local" in lowered and "url" in lowered) or ("url" in lowered and ("http" in lowered or "escribe" in lowered or "permite" in lowered)):
        return OperationalErrorInfo(
            "url_policy_rejected",
            f"[REAL] {error_type}: {text}",
            "Usar una URL HTTP/S pública; la política bloquea loopback y redes privadas.",
            {"stage": "url_policy"},
        )
    if "resolve" in lowered or "dns" in lowered or "getaddrinfo" in lowered:
        return OperationalErrorInfo(
            "dns_resolution_failed",
            f"[REAL] {error_type}: {text}",
            "Comprobar la resolución DNS del dominio antes de abrir la página.",
            {"stage": "network"},
        )
    if isinstance(error, PermissionError) or "permiso" in lowered or "permission denied" in lowered:
        return OperationalErrorInfo(
            "command_permission_denied",
            f"[REAL] {error_type}: {text}",
            "Revisar permisos del ejecutable o del directorio de trabajo.",
            {"stage": "command"},
        )
    if "json" in lowered and ("decode" in lowered or "expecting" in lowered or "results" in lowered):
        return OperationalErrorInfo(
            "invalid_tool_output",
            f"[REAL] {error_type}: {text}",
            "Revisar la salida de la herramienta: no produjo JSON válido o incompleto.",
            {"stage": "verification"},
        )
    return OperationalErrorInfo(
        "task_exception",
        f"[REAL] {error_type}: {text}",
        "Revisar la traza completa del paso fallido y corregir la causa antes de repetir.",
        {"stage": "task"},
    )


def socket_gaierror_type() -> type[BaseException]:
    # Import local para mantener el módulo ligero y fácil de probar.
    import socket

    return socket.gaierror

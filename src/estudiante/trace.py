"""Traza de pasos en vivo compartida por tareas, comandos y navegador."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Callable, Iterator


StepCallback = Callable[..., None]
_CURRENT_CALLBACK: ContextVar[StepCallback | None] = ContextVar(
    "estudiante_step_callback", default=None
)


@contextmanager
def bind_step_callback(callback: StepCallback | None) -> Iterator[None]:
    """Activa un callback de pasos solo durante la ejecución de una tarea."""

    token = _CURRENT_CALLBACK.set(callback)
    try:
        yield
    finally:
        _CURRENT_CALLBACK.reset(token)


def emit_step(
    stage: str,
    status: str,
    title: str,
    *,
    detail: str = "",
    source: str = "entorno",
    metadata: dict[str, Any] | None = None,
    started: float | None = None,
) -> None:
    """Emite un paso sin romper la tarea si el observador no está disponible."""

    callback = _CURRENT_CALLBACK.get()
    if callback is None:
        return
    callback(
        stage=stage,
        status=status,
        title=title,
        detail=detail,
        source=source,
        metadata=metadata or {},
        started=started,
    )

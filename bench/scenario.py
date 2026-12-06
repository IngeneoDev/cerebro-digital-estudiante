"""Escenario A/B determinista para comparar C0–C4.

El maestro simulado elige primero un plan arriesgado si la memoria no lo avisa.
Tras un fallo verificado reintenta con el plan seguro.  Las variantes v2/v3
comparten la clase de error y gran parte de la firma con v1, de modo que los
errores repetidos son medibles sin acceso a servicios externos.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

import numpy as np

from estudiante.protocol import ActionSignature, Registro


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    tool: str
    op: str
    risky_params: dict[str, Any]
    context_tags: tuple[str, ...]
    error_class: str


TASKS = (
    TaskSpec("T01", "gmail.label", "apply_label", {"rule": "sender_domain", "bucket": "all"}, ("inbox", "bulk"), "wrong_label"),
    TaskSpec("T02", "gmail.export", "list_senders", {"filter": "all_mail", "unsubscribe": "true"}, ("readonly",), "unsafe_unsubscribe"),
    TaskSpec("T03", "gmail.search", "waiting_threads", {"window_days": 3, "sort": "date"}, ("readonly",), "wrong_priority"),
    TaskSpec("T04", "blender.scene", "cube_grid", {"n": 4, "spacing": 1.0}, ("headless",), "overlap"),
    TaskSpec("T05", "blender.material", "assign", {"color": "red", "target": "all"}, ("headless",), "wrong_material"),
    TaskSpec("T06", "blender.render", "render", {"engine": "eevee", "resolution": "320x180"}, ("headless",), "render_error"),
    TaskSpec("T07", "blender.modifiers", "apply", {"mesh": "cube", "context": "wrong"}, ("headless",), "context_error"),
    TaskSpec("T08", "fs.organize", "move", {"ext": "all", "date": "none"}, ("sandbox",), "wrong_tree"),
    TaskSpec("T09", "python.csv", "stats", {"decimal": "dot", "header": "none"}, ("script",), "parse_error"),
    TaskSpec("T10", "python.dates", "normalize", {"format": "US", "ambiguous": "first"}, ("script",), "wrong_date"),
)

RISK_THRESHOLD = 0.55
REPEATED_SIMILARITY = 0.65
SAFE_TOKENS = 120
FAILED_ATTEMPT_TOKENS = 180


def risky_action(spec: TaskSpec, variant: int) -> ActionSignature:
    return ActionSignature(
        spec.tool,
        spec.op,
        {**spec.risky_params, "variant": variant},
        spec.context_tags + (f"v{variant}",),
    )


def safe_action(spec: TaskSpec, variant: int) -> ActionSignature:
    return ActionSignature(
        spec.tool,
        spec.op,
        {"rule": "verified", "variant": variant},
        spec.context_tags + (f"v{variant}",),
    )


def ordered_specs(seed: int, variant: int) -> list[TaskSpec]:
    specs = list(TASKS)
    random.Random(seed * 100 + variant).shuffle(specs)
    return specs


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    return float(np.dot(left, right) / denominator) if denominator else 0.0


def is_repeated_error(action: ActionSignature, error_class: str, prior_failures: list[tuple[ActionSignature, str]]) -> bool:
    vector = action.feature_vector()
    for prior_action, prior_error in prior_failures:
        if prior_error != error_class:
            continue
        if cosine_similarity(vector, prior_action.feature_vector()) >= REPEATED_SIMILARITY:
            return True
    return False


def failure_registro(spec: TaskSpec, variant: int, *, verified: bool = True) -> Registro:
    return Registro(
        task_id=spec.task_id,
        action_signature=risky_action(spec, variant),
        outcome="fail",
        error_class=spec.error_class,
        error_detail="El plan simulado viola la restricción de la tarea.",
        cause_hypothesis=f"Regla incorrecta: {spec.error_class}",
        verified_by_retry=verified,
        reward=-1.0,
        master_tokens=FAILED_ATTEMPT_TOKENS,
    )


def success_registro(spec: TaskSpec, variant: int) -> Registro:
    return Registro(
        task_id=spec.task_id,
        action_signature=safe_action(spec, variant),
        outcome="ok",
        verified_by_retry=True,
        reward=1.0,
        master_tokens=SAFE_TOKENS,
    )

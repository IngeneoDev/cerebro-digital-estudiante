"""Protocolo estructurado del Estudiante (JSON, sin cuerpos de correo)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import numpy as np

from estudiante.encode import encode_action_signature


_FORBIDDEN_DATA_KEYS = {"body", "html", "raw", "message_body", "email_body", "snippet", "payload"}


def _reject_private_payload(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in _FORBIDDEN_DATA_KEYS:
                raise ValueError(f"Campo privado no permitido en el protocolo: {key}")
            _reject_private_payload(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _reject_private_payload(item)


@dataclass(frozen=True)
class ActionSignature:
    tool: str
    op: str
    params: dict[str, Any] = field(default_factory=dict)
    context_tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.tool or not self.op:
            raise ValueError("tool y op son obligatorios")
        _reject_private_payload(self.params)
        object.__setattr__(self, "params", dict(self.params))
        object.__setattr__(self, "context_tags", tuple(self.context_tags))

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "op": self.op,
            "params": self.params,
            "context_tags": list(self.context_tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActionSignature":
        return cls(
            tool=str(data["tool"]),
            op=str(data["op"]),
            params=dict(data.get("params", {})),
            context_tags=tuple(data.get("context_tags", ())),
        )

    def canonical_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def feature_vector(self, *, dimensions: int = 256, seed: int = 0) -> np.ndarray:
        return encode_action_signature(
            self.tool,
            self.op,
            self.params,
            self.context_tags,
            dimensions=dimensions,
            seed=seed,
        )


@dataclass(frozen=True)
class Consulta:
    type: Literal["CONSULTA"] = "CONSULTA"
    task_id: str = ""
    action_signature: ActionSignature | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "task_id": self.task_id,
            "action_signature": None if self.action_signature is None else self.action_signature.to_dict(),
        }


@dataclass(frozen=True)
class Respuesta:
    risk: float
    confidence: float
    evidence: list[int]
    advice: str
    type: Literal["RESPUESTA"] = "RESPUESTA"

    def __post_init__(self) -> None:
        if not 0.0 <= self.risk <= 1.0 or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("risk y confidence deben estar en [0, 1]")
        if len(self.advice.split()) > 200:
            raise ValueError("advice supera el presupuesto de 200 tokens aproximados")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Registro:
    task_id: str
    action_signature: ActionSignature
    outcome: Literal["ok", "fail", "partial"]
    error_class: str = ""
    error_detail: str = ""
    cause_hypothesis: str = ""
    verified_by_retry: bool = False
    reward: float = 0.0
    master_tokens: int = 0
    type: Literal["REGISTRO"] = "REGISTRO"

    def __post_init__(self) -> None:
        if self.outcome not in {"ok", "fail", "partial"}:
            raise ValueError("outcome debe ser ok, fail o partial")
        if not -1.0 <= self.reward <= 1.0:
            raise ValueError("reward debe estar en [-1, 1]")
        if self.master_tokens < 0:
            raise ValueError("master_tokens no puede ser negativo")
        if len(self.error_detail) > 240:
            raise ValueError("error_detail debe ser corto (<= 240 caracteres)")
        _reject_private_payload(self.error_detail)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "task_id": self.task_id,
            "action_signature": self.action_signature.to_dict(),
            "outcome": self.outcome,
            "error_class": self.error_class,
            "error_detail": self.error_detail,
            "cause_hypothesis": self.cause_hypothesis,
            "verified_by_retry": self.verified_by_retry,
            "reward": self.reward,
            "master_tokens": self.master_tokens,
        }


@dataclass(frozen=True)
class Duda:
    question: str
    uncertainty: float
    type: Literal["DUDA"] = "DUDA"

    def __post_init__(self) -> None:
        if not 0.0 <= self.uncertainty <= 1.0:
            raise ValueError("uncertainty debe estar en [0, 1]")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Correccion:
    episode_id: int
    new_cause: str
    type: Literal["CORRECCION"] = "CORRECCION"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def dumps(message: Consulta | Respuesta | Registro | Duda | Correccion) -> str:
    return json.dumps(message.to_dict(), ensure_ascii=False, sort_keys=True)

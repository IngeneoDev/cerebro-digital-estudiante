"""Interfaz común de tareas y verificación."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class VerificationResult:
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    human_sample_required: bool = False
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checks": self.checks,
            "metrics": self.metrics,
            "human_sample_required": self.human_sample_required,
            "notes": self.notes,
        }


class BaseTask:
    task_id: str
    family: str

    def __init__(self, workspace: str | Path, variant: int = 1) -> None:
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.variant = variant

    def run(self) -> dict[str, Any]:
        raise NotImplementedError

    def verify(self, result: dict[str, Any]) -> VerificationResult:
        raise NotImplementedError

from __future__ import annotations

from typing import Any

from tasks.base import VerificationResult


EXPECTED_MIN_VERTICES = {1: 50, 2: 50, 3: 50}


def verify(result: dict[str, Any]) -> VerificationResult:
    expected = EXPECTED_MIN_VERTICES[result.get("variant", 1)]
    checks = {
        "vertex_count_gt_50": result["vertices"] > expected,
        "no_exception": not result["exception"],
        "modifiers_applied": result["modifiers"] == [],
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"vertices": result["vertices"], "expected": expected})

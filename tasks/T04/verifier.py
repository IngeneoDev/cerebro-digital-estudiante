from __future__ import annotations

from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    expected = result["n"] ** 2
    checks = {
        "object_count": result["object_count"] == expected,
        "no_overlaps": result["overlaps"] == 0,
        "bounds_count": len(result["bounds"]) == expected,
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"objects": result["object_count"], "overlaps": result["overlaps"]})

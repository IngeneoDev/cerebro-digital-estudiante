from __future__ import annotations

from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    expected = result["expected_color"]
    checks = {"material_exists": result["material_exists"], "three_objects": len(result["rows"]) == 3}
    color_ok = True
    assigned_ok = True
    for row in result["rows"]:
        assigned_ok = assigned_ok and "AssignedColor" in row["materials"]
        if not row["colors"]:
            color_ok = False
            continue
        color_ok = color_ok and all(abs(row["colors"][0][index] - expected[index]) <= 1e-6 for index in range(3))
    checks["assigned"] = assigned_ok
    checks["color_tolerance"] = color_ok
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"objects": len(result["rows"])})

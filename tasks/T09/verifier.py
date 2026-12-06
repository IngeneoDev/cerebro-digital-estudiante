from __future__ import annotations

import json
import math
from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    with open(result["output"], encoding="utf-8") as handle:
        observed = json.load(handle)
    with open(result["source"], newline="", encoding="utf-8-sig") as handle:
        source_rows = list(handle)
    checks = {
        "source_exists": len(source_rows) > 1,
        "rows": observed["rows"] == result["result"]["rows"],
        "result_matches": observed == result["result"],
    }
    finite = True
    for column in observed["columns"].values():
        for metric in column.values():
            if isinstance(metric, float) and not math.isfinite(metric):
                finite = False
    checks["finite_metrics"] = finite
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics=observed)

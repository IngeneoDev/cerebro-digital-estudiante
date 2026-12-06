from __future__ import annotations

import json
import re
from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    with open(result["output"], encoding="utf-8") as handle:
        rows = json.load(handle)
    iso_ok = all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["output"]) for row in rows)
    unchanged = rows == result["rows"]
    no_lost = len(rows) == len({row["input"] for row in rows})
    checks = {"iso8601": iso_ok, "unchanged_output": unchanged, "no_lost_rows": no_lost}
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"rows": len(rows)})

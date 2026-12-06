from __future__ import annotations

import json
from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    with open(result["output"], encoding="utf-8") as handle:
        rows = json.load(handle)
    required = {"thread_id", "priority", "days_waiting", "sender_domain"}
    format_ok = all(set(row) == required for row in rows)
    order_ok = rows == sorted(rows, key=lambda row: (row["priority"], -row["days_waiting"], row["thread_id"]))
    age_ok = all(row["days_waiting"] > 3.0 for row in rows)
    ids_match = [row["thread_id"] for row in rows] == [row["thread_id"] for row in result["rows"]]
    checks = {"format": format_ok, "priority_order": order_ok, "older_than_3_days": age_ok, "ids_match": ids_match}
    return VerificationResult(
        passed=all(checks.values()),
        checks=checks,
        metrics={"threads": len(rows)},
        human_sample_required=True,
        notes="Pendiente muestra humana de 20; solo metadatos simulados.",
    )

from __future__ import annotations

import csv
from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    with open(result["output"], newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        columns = reader.fieldnames or []
    expected = {(row["sender_domain"], row["message_id"]) for row in result["rows"]}
    observed = {(row["sender_domain"], row["message_id"]) for row in rows}
    checks = {
        "columns": columns == ["sender_domain", "message_id", "list_unsubscribe"],
        "rows_match": observed == expected,
        "all_list_unsubscribe": all(row["list_unsubscribe"] == "true" for row in rows),
        "no_unsubscribe": result["unsubscribe_calls"] == 0,
    }
    return VerificationResult(
        passed=all(checks.values()),
        checks=checks,
        metrics={"rows": len(rows)},
        human_sample_required=True,
        notes="Pendiente muestra humana de 20; entorno simulado de solo lectura.",
    )

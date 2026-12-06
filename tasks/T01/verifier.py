from __future__ import annotations

from typing import Any

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    plan = result["plan"]
    messages = {message.id: message for message in result["messages"]}
    unique = len({row["message_id"] for row in plan}) == len(plan)
    labels_match = all(row["label"] == messages[row["message_id"]].expected_label for row in plan)
    no_duplicates_second_run = result["plan"] == result["second_plan"]
    no_delete_move = not result["deleted_ids"] and not result["moved_ids"]
    applied_match = result["plan"] == result["applied_plan"]
    checks = {
        "plan_200": len(plan) == 200,
        "unique_ids": unique,
        "labels_match": labels_match,
        "second_run_no_duplicates": no_duplicates_second_run,
        "no_delete_or_move": no_delete_move,
        "applied_equals_plan": applied_match,
    }
    return VerificationResult(
        passed=all(checks.values()),
        checks=checks,
        metrics={"planned": len(plan), "correct_labels": sum(labels_match for _ in plan)},
        human_sample_required=True,
        notes="Pendiente muestra humana de 30 con >=85% de precisión; no se accedió a Gmail real.",
    )

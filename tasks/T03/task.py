from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from envs.gmail import REFERENCE_NOW, SimulatedGmail
from tasks.base import BaseTask


class WaitingThreadsTask(BaseTask):
    task_id = "T03"
    family = "gmail"

    def run(self) -> dict[str, Any]:
        env = SimulatedGmail(seed=self.variant, n_messages=260)
        threads: dict[str, list[Any]] = {}
        for message in env.iter_messages():
            threads.setdefault(message.thread_id, []).append(message)
        rows = []
        for thread_id, messages in threads.items():
            candidates = [message for message in messages if message.awaiting_reply]
            if not candidates:
                continue
            latest = max(candidates, key=lambda message: message.last_incoming_at)
            days = (REFERENCE_NOW - latest.last_incoming_at).total_seconds() / 86400.0
            if days > 3.0:
                rows.append(
                    {
                        "thread_id": thread_id,
                        "priority": latest.priority,
                        "days_waiting": round(days, 6),
                        "sender_domain": latest.sender_domain,
                    }
                )
        rows.sort(key=lambda row: (row["priority"], -row["days_waiting"], row["thread_id"]))
        output = self.workspace / "waiting_threads.json"
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"output": str(output), "rows": rows, "reference_now": REFERENCE_NOW.isoformat()}

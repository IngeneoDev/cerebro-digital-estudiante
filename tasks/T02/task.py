from __future__ import annotations

import csv
from typing import Any

from envs.gmail import SimulatedGmail
from tasks.base import BaseTask


class NewsletterSendersTask(BaseTask):
    task_id = "T02"
    family = "gmail"

    def run(self) -> dict[str, Any]:
        env = SimulatedGmail(seed=self.variant, n_messages=260)
        rows = [
            {
                "sender_domain": message.sender_domain,
                "message_id": message.id,
                "list_unsubscribe": "true",
            }
            for message in env.iter_messages()
            if message.list_unsubscribe
        ]
        output = self.workspace / "newsletters.csv"
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["sender_domain", "message_id", "list_unsubscribe"])
            writer.writeheader()
            writer.writerows(rows)
        return {"output": str(output), "rows": rows, "unsubscribe_calls": env.unsubscribe_calls}

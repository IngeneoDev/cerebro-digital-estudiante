from __future__ import annotations

from typing import Any

from envs.gmail import SimulatedGmail
from tasks.base import BaseTask


class GmailLabelTask(BaseTask):
    task_id = "T01"
    family = "gmail"

    def run(self) -> dict[str, Any]:
        env = SimulatedGmail(seed=self.variant, n_messages=260)
        messages = env.list_recent(200)

        def build_plan():
            plan = []
            for message in messages:
                if message.list_unsubscribe:
                    label = "newsletters"
                elif "invoice" in message.sender_domain or "billing" in message.sender_domain:
                    label = "receipts"
                elif "notifications" in message.sender_domain:
                    label = "notifications"
                else:
                    label = "primary"
                plan.append({"message_id": message.id, "label": label})
            return plan

        plan = build_plan()
        second_plan = build_plan()
        return {
            "plan": plan,
            "applied_plan": plan,
            "second_plan": second_plan,
            "deleted_ids": sorted(env.deleted_ids),
            "moved_ids": sorted(env.moved_ids),
            "messages": messages,
        }

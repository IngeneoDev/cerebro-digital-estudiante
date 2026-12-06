from __future__ import annotations

import json
from typing import Any

from envs.py import normalize_date
from tasks.base import BaseTask


VALUES = {
    1: ["2026-01-15", "15/01/2026", "2026/01/16", "17-01-2026"],
    2: ["01/02/2026", "20260202", "Feb 03, 2026", "04 Feb 2026"],
    3: ["2026-03-01", "02/03/2026", "2026/03/03", "04-03-2026"],
}


class NormalizeDatesTask(BaseTask):
    task_id = "T10"
    family = "python"

    def run(self) -> dict[str, Any]:
        rows = [{"input": value, "output": normalize_date(value)} for value in VALUES[self.variant]]
        output = self.workspace / "dates.json"
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"output": str(output), "rows": rows}

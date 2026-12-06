from __future__ import annotations

import csv
import json
from typing import Any

from envs.py import compute_csv_stats
from tasks.base import BaseTask


VARIANT_ROWS = {
    1: [("10", "a"), ("20,5", "b"), ("", "b"), ("oops", "c"), ("5", "c")],
    2: [("3,25", "x"), ("1.75", "x"), ("", "y"), ("2", "y"), ("-4,5", "z")],
    3: [("100", "r"), ("200", "r"), ("bad", "s"), ("50,5", "s"), ("", "t"), ("25", "t")],
}


class CsvStatsTask(BaseTask):
    task_id = "T09"
    family = "python"

    def run(self) -> dict[str, Any]:
        source = self.workspace / "dirty.csv"
        output = self.workspace / "stats.json"
        with source.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["value", "group"])
            writer.writerows(VARIANT_ROWS[self.variant])
        result = compute_csv_stats(source)
        output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return {"output": str(output), "source": str(source), "result": result}

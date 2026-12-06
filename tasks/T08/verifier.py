from __future__ import annotations

from typing import Any

from tasks.base import VerificationResult


def expected_tree(variant: int) -> list[str]:
    prefixes = {
        1: ["pdf/2026/01/2026-01-15_report.pdf", "pdf/2026/01/2026-01-20_invoice.pdf", "jpg/2026/02/2026-02-02_photo.jpg", "txt/2026/02/2026-02-10_notes.txt"],
        2: ["csv/2025/12/2025-12-31_a.csv", "csv/2026/03/2026-03-01_b.csv", "png/2026/03/2026-03-02_c.png", "png/2026/03/2026-03-03_d.png"],
        3: ["docx/2026/04/2026-04-01_x.docx", "docx/2026/04/2026-04-02_y.docx", "mp3/2026/05/2026-05-01_z.mp3", "mp3/2026/05/2026-05-02_w.mp3"],
    }
    return sorted(prefixes[variant])


def verify(result: dict[str, Any]) -> VerificationResult:
    expected = expected_tree(result["variant"])
    observed = sorted(result["tree"])
    checks = {"tree_matches": observed == expected, "inbox_empty": not any(path.startswith("inbox/") for path in observed)}
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"files": len(observed)})

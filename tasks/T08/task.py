from __future__ import annotations

import re
from typing import Any

from envs.fs import FileSandbox
from tasks.base import BaseTask


FILES = {
    1: ["2026-01-15_report.pdf", "2026-01-20_invoice.pdf", "2026-02-02_photo.jpg", "2026-02-10_notes.txt"],
    2: ["2025-12-31_a.csv", "2026-03-01_b.csv", "2026-03-02_c.png", "2026-03-03_d.png"],
    3: ["2026-04-01_x.docx", "2026-04-02_y.docx", "2026-05-01_z.mp3", "2026-05-02_w.mp3"],
}


class OrganizeFilesTask(BaseTask):
    task_id = "T08"
    family = "fs"

    def run(self) -> dict[str, Any]:
        sandbox = FileSandbox(self.workspace)
        sandbox.reset()
        inbox = sandbox.root / "inbox"
        inbox.mkdir()
        for name in FILES[self.variant]:
            (inbox / name).write_text(name, encoding="utf-8")
        for path in list(inbox.iterdir()):
            match = re.match(r"(\d{4})-(\d{2})-(\d{2})_(.+)", path.name)
            if not match:
                raise ValueError(f"Nombre de archivo inválido: {path.name}")
            year, month, _, _ = match.groups()
            extension = path.suffix.lower().lstrip(".")
            destination = sandbox.root / extension / year / month / path.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            path.replace(destination)
        return {"tree": sandbox.tree(), "root": str(sandbox.root), "variant": self.variant}

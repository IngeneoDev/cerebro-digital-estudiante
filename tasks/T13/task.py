from __future__ import annotations

from pathlib import Path
from typing import Any

from estudiante.browser_research import run_research
from tasks.base import BaseTask


class WebResearchTask(BaseTask):
    task_id = "T13"
    family = "browser"

    def __init__(
        self,
        workspace: str | Path,
        variant: int = 1,
        *,
        urls: list[str] | None = None,
        instruction: str = "",
        allow_private: bool = False,
    ) -> None:
        super().__init__(workspace, variant)
        self.urls = urls
        self.instruction = instruction
        self.allow_private = allow_private

    def run(self) -> dict[str, Any]:
        return run_research(
            instruction=self.instruction,
            urls=self.urls or [],
            workspace=self.workspace,
            variant=self.variant,
            allow_private=self.allow_private,
        )

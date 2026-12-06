from __future__ import annotations

import json
from typing import Any

from PIL import Image, ImageStat

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    with open(result["metadata"], encoding="utf-8") as handle:
        metadata = json.load(handle)
    with Image.open(result["output"]) as image:
        size = image.size
        extrema = image.convert("RGB").getextrema()
    non_empty = any(low != high for low, high in extrema)
    checks = {
        "png_exists": result["output"].endswith(".png"),
        "dimensions": size == (320, 180),
        "non_empty": non_empty,
        "camera": metadata["camera"],
        "light": metadata["lights"] >= 1,
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"size": list(size), "extrema": extrema})

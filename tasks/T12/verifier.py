from __future__ import annotations

from typing import Any

from PIL import Image

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    names = {row["name"] for row in result["rows"]}
    required = {"Torso", "Head", "Hair", "JerseyNumber7", "Football", "Bota_-1", "Bota_1", "Podio"}
    materials = {name for row in result["rows"] for name in row["materials"]}
    with Image.open(result["output"]) as image:
        size = image.size
        extrema = image.convert("RGB").getextrema()
    checks = {
        "object_count": result["object_count"] >= 25,
        "required_parts": required.issubset(names),
        "materials": {"Camiseta", "Piel", "Numero 7", "Balon blanco"}.issubset(materials),
        "camera": result["camera"],
        "lights": result["lights"] >= 3,
        "png_dimensions": size == (640, 720),
        "non_empty": any(low != high for low, high in extrema),
        "blend_exists": result["blend"].endswith(".blend"),
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics={"objects": result["object_count"], "size": list(size), "materials": len(materials)})

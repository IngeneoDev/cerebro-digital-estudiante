from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from tasks.base import VerificationResult


def verify(result: dict[str, Any]) -> VerificationResult:
    names = {row["name"] for row in result["rows"]}
    required = {"Torso", "Head", "Hair", "JerseyNumber7", "PortugalCrest", "Antebrazo_-1", "Antebrazo_1", "Bota_-1", "Bota_1", "Podio"}
    materials = {name for row in result["rows"] for name in row["materials"]}
    with Image.open(result["output"]) as image:
        size = image.size
        extrema = image.convert("RGB").getextrema()
        rendered = np.asarray(image.convert("HSV").resize((128, 128)), dtype=np.float32)
    reference_path = Path(__file__).resolve().parents[2] / "static" / "references" / "cr7_reference.jpg"
    with Image.open(reference_path) as reference_image:
        reference = np.asarray(reference_image.convert("HSV").resize((128, 128)), dtype=np.float32)

    def kit_masks(array: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        hue, saturation, value = array[..., 0], array[..., 1], array[..., 2]
        red = ((hue < 18) | (hue > 235)) & (saturation > 90) & (value > 55)
        green = (hue > 38) & (hue < 115) & (saturation > 75) & (value > 35)
        return red, green

    ref_red_mask, ref_green_mask = kit_masks(reference)
    out_red_mask, out_green_mask = kit_masks(rendered)
    ref_red, ref_green = float(ref_red_mask.mean()), float(ref_green_mask.mean())
    out_red, out_green = float(out_red_mask.mean()), float(out_green_mask.mean())
    color_distances = []
    for ref_mask, out_mask in ((ref_red_mask, out_red_mask), (ref_green_mask, out_green_mask)):
        if ref_mask.any() and out_mask.any():
            ref_median = np.median(reference[ref_mask], axis=0)
            out_median = np.median(rendered[out_mask], axis=0)
            color_distances.append(float(np.mean(np.abs(ref_median - out_median)) / 255.0))
    palette_distance = float(np.mean(color_distances)) if color_distances else 1.0
    palette_similarity = max(0.0, 1.0 - palette_distance)
    checks = {
        "object_count": result["object_count"] >= 25,
        "required_parts": required.issubset(names),
        "materials": {"Camiseta", "Piel", "Numero 7"}.issubset(materials),
        "camera": result["camera"],
        "lights": result["lights"] >= 3,
        "png_dimensions": size == (640, 720),
        "non_empty": any(low != high for low, high in extrema),
        "blend_exists": result["blend"].endswith(".blend"),
        "reference_present": reference_path.is_file(),
    }
    if result["variant"] == 1:
        # Lección aprendida de episodios previos: no basta con que exista una
        # camiseta roja; debe tener presencia y paleta semejantes al retrato.
        checks["reference_palette"] = palette_similarity >= 0.72
        checks["red_kit_coverage"] = out_red >= 0.08
        checks["green_kit_coverage"] = out_green >= 0.03
    metrics = {
        "objects": result["object_count"],
        "size": list(size),
        "materials": len(materials),
        "reference_palette_similarity": palette_similarity,
        "reference_red_coverage": ref_red,
        "rendered_red_coverage": out_red,
        "reference_green_coverage": ref_green,
        "rendered_green_coverage": out_green,
        "identity_verified": False,
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics=metrics)

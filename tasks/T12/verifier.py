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
    detailed = result["variant"] in {4, 5, 6}
    anatomical = result["variant"] in {5, 6}
    if detailed:
        required |= {"OjoBlanco_-1", "Iris_-1", "Ceja_-1", "MechonFrontal_0", "LenguaBota_-1_0", "Dedo_-1_0", "PuñoVerde_1"}
    with Image.open(result["output"]) as image:
        size = image.size
        extrema = image.convert("RGB").getextrema()
        rendered = np.asarray(image.convert("HSV").resize((128, 128)), dtype=np.float32)
    detail_size = None
    detail_extrema = None
    hands_size = None
    hands_extrema = None
    if anatomical:
        with Image.open(result["hands_output"]) as hands_image:
            hands_size = hands_image.size
            hands_extrema = hands_image.convert("RGB").getextrema()
    if detailed:
        with Image.open(result["detail_output"]) as detail_image:
            detail_size = detail_image.size
            detail_extrema = detail_image.convert("RGB").getextrema()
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
        "object_count": result["object_count"] >= (120 if detailed else 25),
        "required_parts": required.issubset(names),
        "materials": {"Camiseta", "Piel", "Numero 7"}.issubset(materials),
        "material_count": len(materials) >= (20 if detailed else 10),
        "camera": result["camera"],
        "lights": result["lights"] >= 3,
        "png_dimensions": size == ((900, 1000) if detailed else (640, 720)),
        "non_empty": any(low != high for low, high in extrema),
        "blend_exists": Path(result["blend"]).is_file(),
        "reference_present": reference_path.is_file(),
        "identity_not_claimed": result.get("identity_verified", False) is False,
    }
    if detailed:
        checks.update({
            "triangle_budget": int(result.get("triangles", 0)) >= 50_000,
            "hair_strands": int(result.get("hair_strands", 0)) >= 15,
            "detail_parts": int(result.get("detail_parts", 0)) >= 25,
            "adult_proportion": 6.0 <= float(result.get("body_height", 0)) / float(result.get("head_height", 1)) <= 8.5,
            "detail_render": detail_size == (900, 900) and any(low != high for low, high in detail_extrema),
        })
    if anatomical:
        required |= {"Muslo_-1", "Muslo_1", "Musculo_Biceps_-1", "Musculo_Biceps_1", "Pomulo_-1", "Pomulo_1", "Dedo_-1_0_2", "Dedo_1_0_2", "Pulgar_-1_1", "Pulgar_1_1", "Una_-1_0", "Una_1_0"}
        required.discard("Dedo_-1_0")  # v5/v6 usan tres falanges explícitas por dedo.
        checks.update({
            "required_parts": required.issubset(names),
            "hands_render": hands_size == (900, 700) and any(low != high for low, high in hands_extrema),
            "finger_segments": int(result.get("finger_segments", 0)) >= 24,
            "muscles": int(result.get("muscles", 0)) >= 10,
            "symmetry_pairs": int(result.get("symmetry_pairs", 0)) >= 20,
            "macroscopic_symmetry": float(result.get("symmetry_max_center_error", 1)) < 1e-5 and float(result.get("symmetry_max_size_error", 1)) < 1e-5,
        })
    if result["variant"] == 1:
        # Lección aprendida de episodios previos: no basta con que exista una
        # camiseta roja; debe tener presencia y paleta semejantes al retrato.
        checks["reference_palette"] = palette_similarity >= 0.72
        checks["red_kit_coverage"] = out_red >= 0.08
        checks["green_kit_coverage"] = out_green >= 0.03
    if result["variant"] == 6:
        ratios = result.get("anatomical_ratios", {})
        checks.update({
            "measured_head_proportion": 0.135 <= float(ratios.get("head_height", 0)) <= 0.165,
            "measured_shoulder_width": 0.32 <= float(ratios.get("shoulder_width", 1)) <= 0.39,
            "measured_neck_ratio": 0.72 <= float(ratios.get("neck_to_head_width", 0)) <= 0.88,
            "measured_knee_height": 0.27 <= float(ratios.get("knee_height", 0)) <= 0.30,
            "measured_foot_length": 0.14 <= float(ratios.get("foot_length", 0)) <= 0.16,
        })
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
        "triangles": int(result.get("triangles", 0)),
        "hair_strands": int(result.get("hair_strands", 0)),
        "detail_parts": int(result.get("detail_parts", 0)),
        "detail_render_size": list(detail_size) if detail_size else None,
        "hands_render_size": list(hands_size) if hands_size else None,
        "finger_segments": int(result.get("finger_segments", 0)),
        "muscles": int(result.get("muscles", 0)),
        "symmetry_pairs": int(result.get("symmetry_pairs", 0)),
        "symmetry_max_center_error": float(result.get("symmetry_max_center_error", 0)),
        "symmetry_max_size_error": float(result.get("symmetry_max_size_error", 0)),
        "anatomical_ratios": result.get("anatomical_ratios", {}),
    }
    return VerificationResult(passed=all(checks.values()), checks=checks, metrics=metrics)

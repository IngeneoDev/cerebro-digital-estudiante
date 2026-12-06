"""Utilidades Python verificables para T9 y T10."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any


def compute_csv_stats(path: str | Path) -> dict[str, Any]:
    """Lee un CSV sucio y calcula conteos/sumas/medias por columna numérica."""

    numeric: dict[str, list[float]] = {}
    rows = 0
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            rows += 1
            for key, value in raw.items():
                if key is None or value is None:
                    continue
                text = value.strip().replace(",", ".")
                if not text:
                    continue
                try:
                    number = float(text)
                except ValueError:
                    continue
                numeric.setdefault(key, []).append(number)
    return {
        "rows": rows,
        "columns": {
            key: {
                "count": len(values),
                "sum": float(sum(values)),
                "mean": float(sum(values) / len(values)) if values else None,
                "min": float(min(values)) if values else None,
                "max": float(max(values)) if values else None,
            }
            for key, values in numeric.items()
        },
    }


def normalize_date(value: str) -> str:
    text = value.strip()
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%Y%m%d",
        "%b %d, %Y",
        "%d %b %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Fecha no reconocida: {value!r}")

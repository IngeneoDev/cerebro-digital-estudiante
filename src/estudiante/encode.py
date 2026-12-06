"""Codificación determinista de firmas de acción a 256 canales PN."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np


def _hash_feature(feature: str, dimensions: int, seed: int) -> tuple[int, float]:
    digest = hashlib.blake2b(f"{seed}:{feature}".encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    index = value % dimensions
    sign = 1.0 if (value >> 63) & 1 else -1.0
    return index, sign


def flatten_features(params: Mapping[str, Any] | None = None, context_tags: Iterable[str] = ()) -> list[str]:
    """Convierte parámetros y etiquetas en características estables."""

    features: list[str] = []
    if params:
        for key, value in sorted(params.items(), key=lambda item: str(item[0])):
            if isinstance(value, (list, tuple, set)):
                for item in sorted(value, key=str):
                    features.append(f"{key}={item}")
            else:
                features.append(f"{key}={value}")
    features.extend(f"context:{tag}" for tag in sorted(context_tags))
    return features


def encode_features(
    features: Iterable[str],
    *,
    dimensions: int = 256,
    seed: int = 0,
    normalize: bool = True,
) -> np.ndarray:
    """Hashea rasgos a un vector firmado y lo normaliza en L2."""

    if dimensions < 1:
        raise ValueError("dimensions debe ser >= 1")
    vector = np.zeros(dimensions, dtype=np.float64)
    for feature in features:
        index, sign = _hash_feature(str(feature), dimensions, seed)
        vector[index] += sign
    if normalize and np.linalg.norm(vector) > 0:
        vector /= np.linalg.norm(vector)
    return vector


def encode_action_signature(
    tool: str,
    op: str,
    params: Mapping[str, Any] | None = None,
    context_tags: Iterable[str] = (),
    *,
    dimensions: int = 256,
    seed: int = 0,
) -> np.ndarray:
    """Codifica herramienta, operación, parámetros en cubetas y contexto."""

    features = [f"tool:{tool}", f"op:{op}", *flatten_features(params, context_tags)]
    return encode_features(features, dimensions=dimensions, seed=seed)

"""Carga reproducible de conectividad FlyWire compilada por Shiu et al.

El parquet completo tiene ~14,7 M de aristas y puede agotar la memoria si se
materializa con pandas.  Este módulo lo lee por lotes con PyArrow y extrae un
subcircuito inducido alrededor de neuronas semilla.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


@dataclass(frozen=True)
class Subgraph:
    """Subcircuito inducido con índices locales y IDs originales de FlyWire."""

    flywire_ids: np.ndarray
    pre: np.ndarray
    post: np.ndarray
    weights: np.ndarray
    seed_indices: np.ndarray
    mn9_index: int | None
    hops: int

    @property
    def n_neurons(self) -> int:
        return int(self.flywire_ids.size)

    @property
    def n_synapses(self) -> int:
        return int(self.pre.size)


def load_flywire_ids(path: str | Path) -> np.ndarray:
    """Lee la columna de IDs del CSV de completeness de Shiu."""

    frame = pd.read_csv(path, index_col=0)
    if frame.index.hasnans or frame.index.has_duplicates:
        raise ValueError("El CSV de completeness contiene IDs ausentes o duplicados")
    return frame.index.to_numpy(dtype=np.int64)


def extract_subgraph(
    completeness_path: str | Path,
    connectivity_path: str | Path,
    seed_ids: list[int],
    *,
    hops: int = 2,
    batch_size: int = 262_144,
) -> Subgraph:
    """Extrae el subgrafo inducido de ``hops`` saltos alrededor de ``seed_ids``.

    La expansión es bidireccional: incluye vecinos presinápticos y
    postsinápticos.  Tras expansionar, conserva todas las aristas del parquet
    cuyos dos extremos pertenecen al subcircuito.
    """

    if hops < 0:
        raise ValueError("hops debe ser >= 0")
    if batch_size < 1:
        raise ValueError("batch_size debe ser >= 1")

    flywire_ids = load_flywire_ids(completeness_path)
    id_to_index = {int(fid): i for i, fid in enumerate(flywire_ids)}
    missing = [int(fid) for fid in seed_ids if int(fid) not in id_to_index]
    if missing:
        raise ValueError(f"IDs semilla ausentes de completeness: {missing}")

    seed_indices = np.asarray([id_to_index[int(fid)] for fid in seed_ids], dtype=np.int64)
    selected: set[int] = set(seed_indices.tolist())
    parquet = pq.ParquetFile(connectivity_path)
    required = {"Presynaptic_Index", "Postsynaptic_Index", "Excitatory x Connectivity"}
    missing_columns = required.difference(parquet.schema_arrow.names)
    if missing_columns:
        raise ValueError(f"Faltan columnas de conectividad: {sorted(missing_columns)}")

    for _ in range(hops):
        current = np.asarray(sorted(selected), dtype=np.int64)
        outgoing: set[int] = set()
        incoming: set[int] = set()
        for batch in parquet.iter_batches(
            batch_size=batch_size,
            columns=["Presynaptic_Index", "Postsynaptic_Index"],
        ):
            pre = batch.column(0).to_numpy(zero_copy_only=False)
            post = batch.column(1).to_numpy(zero_copy_only=False)
            pre_mask = np.isin(pre, current)
            post_mask = np.isin(post, current)
            outgoing.update(post[pre_mask].tolist())
            incoming.update(pre[post_mask].tolist())
        selected.update(outgoing)
        selected.update(incoming)

    selected_array = np.asarray(sorted(selected), dtype=np.int64)
    local_index = np.full(flywire_ids.size, -1, dtype=np.int32)
    local_index[selected_array] = np.arange(selected_array.size, dtype=np.int32)

    pre_parts: list[np.ndarray] = []
    post_parts: list[np.ndarray] = []
    weight_parts: list[np.ndarray] = []
    for batch in parquet.iter_batches(
        batch_size=batch_size,
        columns=["Presynaptic_Index", "Postsynaptic_Index", "Excitatory x Connectivity"],
    ):
        pre = batch.column(0).to_numpy(zero_copy_only=False)
        post = batch.column(1).to_numpy(zero_copy_only=False)
        weights = batch.column(2).to_numpy(zero_copy_only=False)
        local_pre = local_index[pre]
        local_post = local_index[post]
        mask = (local_pre >= 0) & (local_post >= 0)
        if np.any(mask):
            pre_parts.append(local_pre[mask])
            post_parts.append(local_post[mask])
            weight_parts.append(weights[mask].astype(np.float64, copy=False))

    if pre_parts:
        pre_local = np.concatenate(pre_parts)
        post_local = np.concatenate(post_parts)
        weight_local = np.concatenate(weight_parts)
    else:
        pre_local = np.empty(0, dtype=np.int32)
        post_local = np.empty(0, dtype=np.int32)
        weight_local = np.empty(0, dtype=np.float64)

    mn9_id = 720575940660219265
    mn9_original = id_to_index.get(mn9_id)
    mn9_local = None if mn9_original is None else int(local_index[mn9_original])
    if mn9_local == -1:
        mn9_local = None

    return Subgraph(
        flywire_ids=flywire_ids[selected_array],
        pre=pre_local,
        post=post_local,
        weights=weight_local,
        seed_indices=local_index[seed_indices],
        mn9_index=mn9_local,
        hops=hops,
    )

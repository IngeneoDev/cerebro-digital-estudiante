"""Selección del subcircuito del cuerpo fungiforme desde FlyWire 630."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from estudiante.flywire import Subgraph, extract_subgraph, load_flywire_ids


@dataclass(frozen=True)
class FBSubcircuit:
    subgraph: Subgraph
    pn_indices: np.ndarray
    kc_indices: np.ndarray
    mbon_indices: np.ndarray
    dan_indices: np.ndarray
    mbon_compartment: np.ndarray
    dan_compartment: np.ndarray
    n_compartments: int

    @property
    def counts(self) -> dict[str, int]:
        return {
            "pn": int(self.pn_indices.size),
            "kc": int(self.kc_indices.size),
            "mbon": int(self.mbon_indices.size),
            "dan": int(self.dan_indices.size),
            "compartments": int(self.n_compartments),
            "neurons": self.subgraph.n_neurons,
            "synapses": self.subgraph.n_synapses,
        }


def _local_indices(subgraph: Subgraph, flywire_ids: set[int]) -> np.ndarray:
    return np.flatnonzero(np.isin(subgraph.flywire_ids, np.asarray(sorted(flywire_ids), dtype=np.int64))).astype(
        np.int32
    )


def build_fb_subcircuit(
    completeness_path: str | Path,
    connectivity_path: str | Path,
    annotations_path: str | Path,
    *,
    batch_size: int = 262_144,
) -> FBSubcircuit:
    """Construye PN→KC→MBON con DAN y retroalimentación MBON→DAN.

    PN se seleccionan de la clase `ALPN` con aristas reales a KC.  MBON y DAN
    se filtran por conectividad, no solo por anotación.  Los compartimentos se
    obtienen como componentes conectados del grafo bipartito DAN→MBON.
    """

    flywire_ids = load_flywire_ids(completeness_path)
    id_to_index = {int(fid): i for i, fid in enumerate(flywire_ids)}
    annotations = pd.read_csv(annotations_path, sep="\t", low_memory=False)
    annotations = annotations[annotations["root_id"].isin(id_to_index)].copy()
    annotations["index"] = annotations["root_id"].astype(np.int64).map(id_to_index)

    kc_original = set(annotations.loc[annotations["cell_class"] == "Kenyon_Cell", "index"].astype(int))
    pn_candidates = set(annotations.loc[annotations["cell_class"] == "ALPN", "index"].astype(int))
    mbon_candidates = set(annotations.loc[annotations["cell_class"] == "MBON", "index"].astype(int))
    dan_candidates = set(
        annotations.loc[
            (annotations["cell_class"] == "DAN") & (annotations["top_nt"] == "dopamine"), "index"
        ].astype(int)
    )
    if not kc_original:
        raise ValueError("No se encontraron células de Kenyon anotadas")

    kc_array = np.asarray(sorted(kc_original), dtype=np.int64)
    pn_array = np.asarray(sorted(pn_candidates), dtype=np.int64)
    mbon_array = np.asarray(sorted(mbon_candidates), dtype=np.int64)
    dan_array = np.asarray(sorted(dan_candidates), dtype=np.int64)

    pn_selected: set[int] = set()
    mbon_selected: set[int] = set()
    dan_selected: set[int] = set()
    parquet = pq.ParquetFile(connectivity_path)
    for batch in parquet.iter_batches(
        batch_size=batch_size,
        columns=["Presynaptic_Index", "Postsynaptic_Index"],
    ):
        pre = batch.column(0).to_numpy(zero_copy_only=False)
        post = batch.column(1).to_numpy(zero_copy_only=False)
        pn_mask = np.isin(pre, pn_array) & np.isin(post, kc_array)
        mbon_mask = np.isin(pre, kc_array) & np.isin(post, mbon_array)
        dan_mask = np.isin(pre, dan_array) & np.isin(post, mbon_array)
        pn_selected.update(pre[pn_mask].tolist())
        mbon_selected.update(post[mbon_mask].tolist())
        dan_selected.update(pre[dan_mask].tolist())

    if not pn_selected or not mbon_selected or not dan_selected:
        raise RuntimeError(
            "El subcircuito quedó vacío en alguna clase: "
            f"PN={len(pn_selected)}, MBON={len(mbon_selected)}, DAN={len(dan_selected)}"
        )

    selected_original = kc_original | pn_selected | mbon_selected | dan_selected
    selected_ids = flywire_ids[np.asarray(sorted(selected_original), dtype=np.int64)].tolist()
    subgraph = extract_subgraph(
        completeness_path,
        connectivity_path,
        selected_ids,
        hops=0,
        batch_size=batch_size,
    )

    pn_ids = {int(flywire_ids[index]) for index in pn_selected}
    kc_ids = {int(flywire_ids[index]) for index in kc_original}
    mbon_ids = {int(flywire_ids[index]) for index in mbon_selected}
    dan_ids = {int(flywire_ids[index]) for index in dan_selected}
    pn_indices = _local_indices(subgraph, pn_ids)
    kc_indices = _local_indices(subgraph, kc_ids)
    mbon_indices = _local_indices(subgraph, mbon_ids)
    dan_indices = _local_indices(subgraph, dan_ids)

    dan_position = {int(global_index): position for position, global_index in enumerate(dan_indices)}
    mbon_position = {int(global_index): position for position, global_index in enumerate(mbon_indices)}
    edge_pre: list[int] = []
    edge_post: list[int] = []
    for pre, post in zip(subgraph.pre, subgraph.post, strict=True):
        dan_pos = dan_position.get(int(pre))
        mbon_pos = mbon_position.get(int(post))
        if dan_pos is not None and mbon_pos is not None:
            edge_pre.append(dan_pos)
            edge_post.append(len(dan_indices) + mbon_pos)

    n_dan = int(dan_indices.size)
    n_mbon = int(mbon_indices.size)
    if edge_pre:
        bipartite = coo_matrix(
            (np.ones(len(edge_pre), dtype=np.int8), (edge_pre, edge_post)),
            shape=(n_dan + n_mbon, n_dan + n_mbon),
        )
        n_components, labels = connected_components(bipartite, directed=False)
    else:
        n_components = n_dan + n_mbon
        labels = np.arange(n_components, dtype=np.int32)

    return FBSubcircuit(
        subgraph=subgraph,
        pn_indices=pn_indices,
        kc_indices=kc_indices,
        mbon_indices=mbon_indices,
        dan_indices=dan_indices,
        mbon_compartment=labels[n_dan:].astype(np.int32),
        dan_compartment=labels[:n_dan].astype(np.int32),
        n_compartments=int(n_components),
    )

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from estudiante.flywire import extract_subgraph, load_flywire_ids


def make_fixture(tmp_path: Path) -> tuple[Path, Path]:
    completeness = tmp_path / "completeness.csv"
    pd.DataFrame({"Completed": [True] * 6}, index=pd.Index(range(101, 107), name="FlyWireId")).to_csv(completeness)
    rows = [
        (0, 1, 2),
        (1, 2, -3),
        (2, 3, 4),
        (3, 4, 5),
        (4, 5, -6),
        (5, 0, 7),
        (0, 3, 8),
    ]
    connectivity = tmp_path / "connectivity.parquet"
    pq.write_table(
        pa.table(
            {
                "Presynaptic_Index": pa.array([r[0] for r in rows], type=pa.int64()),
                "Postsynaptic_Index": pa.array([r[1] for r in rows], type=pa.int64()),
                "Excitatory x Connectivity": pa.array([r[2] for r in rows], type=pa.int64()),
            }
        ),
        connectivity,
    )
    return completeness, connectivity


def test_load_ids_and_extract_two_hop_subgraph(tmp_path):
    completeness, connectivity = make_fixture(tmp_path)
    assert load_flywire_ids(completeness).tolist() == [101, 102, 103, 104, 105, 106]

    subgraph = extract_subgraph(completeness, connectivity, [101], hops=2, batch_size=2)

    assert subgraph.n_neurons == 6
    assert subgraph.n_synapses == 7
    assert subgraph.flywire_ids.tolist() == [101, 102, 103, 104, 105, 106]
    assert subgraph.seed_indices.tolist() == [0]
    assert sorted(zip(subgraph.pre.tolist(), subgraph.post.tolist(), subgraph.weights.tolist())) == sorted(
        [
            (0, 1, 2.0),
            (1, 2, -3.0),
            (2, 3, 4.0),
            (3, 4, 5.0),
            (4, 5, -6.0),
            (5, 0, 7.0),
            (0, 3, 8.0),
        ]
    )


def test_zero_hops_returns_only_induced_seed_subgraph(tmp_path):
    completeness, connectivity = make_fixture(tmp_path)
    subgraph = extract_subgraph(completeness, connectivity, [101, 103], hops=0)
    assert subgraph.flywire_ids.tolist() == [101, 103]
    assert subgraph.n_neurons == 2
    assert subgraph.n_synapses == 0


def test_missing_seed_is_rejected(tmp_path):
    completeness, connectivity = make_fixture(tmp_path)
    with pytest.raises(ValueError, match="ausentes"):
        extract_subgraph(completeness, connectivity, [999], hops=1)

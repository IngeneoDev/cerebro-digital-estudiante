from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from estudiante.fb_subcircuit import build_fb_subcircuit


def make_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    ids = list(range(1001, 1010))
    completeness = tmp_path / "completeness.csv"
    pd.DataFrame({"Completed": [True] * len(ids)}, index=pd.Index(ids, name="FlyWireId")).to_csv(completeness)

    annotations = pd.DataFrame(
        {
            "root_id": ids,
            "cell_class": ["ALPN", "ALPN", "Kenyon_Cell", "Kenyon_Cell", "MBON", "MBON", "DAN", "DAN", "CX"],
            "top_nt": ["acetylcholine", "acetylcholine", "dopamine", "dopamine", "glutamate", "gaba", "dopamine", "dopamine", "acetylcholine"],
        }
    )
    annotations_path = tmp_path / "annotations.tsv"
    annotations.to_csv(annotations_path, sep="\t", index=False)

    edges = [
        (0, 2, 1),
        (1, 3, 1),
        (2, 4, 2),
        (3, 5, -3),
        (6, 4, 4),
        (7, 5, 5),
        (4, 6, -6),
        (5, 7, 7),
        (8, 2, 99),
    ]
    connectivity = tmp_path / "connectivity.parquet"
    pq.write_table(
        pa.table(
            {
                "Presynaptic_Index": pa.array([row[0] for row in edges], type=pa.int64()),
                "Postsynaptic_Index": pa.array([row[1] for row in edges], type=pa.int64()),
                "Excitatory x Connectivity": pa.array([row[2] for row in edges], type=pa.int64()),
            }
        ),
        connectivity,
    )
    return completeness, connectivity, annotations_path


def test_builds_real_type_subcircuit_and_compartments(tmp_path):
    completeness, connectivity, annotations = make_fixture(tmp_path)
    result = build_fb_subcircuit(completeness, connectivity, annotations, batch_size=2)

    assert result.counts == {
        "pn": 2,
        "kc": 2,
        "mbon": 2,
        "dan": 2,
        "compartments": 2,
        "neurons": 8,
        "synapses": 8,
    }
    assert result.subgraph.flywire_ids.tolist() == list(range(1001, 1009))
    assert result.mbon_compartment.tolist() == result.dan_compartment.tolist()
    assert len(set(result.mbon_compartment.tolist())) == 2

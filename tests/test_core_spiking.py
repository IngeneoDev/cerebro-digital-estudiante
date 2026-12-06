import numpy as np
import pytest

from estudiante.core_spiking import SpikingConfig, SpikingCore
from estudiante.fb_subcircuit import FBSubcircuit
from estudiante.flywire import Subgraph


def tiny_fb() -> FBSubcircuit:
    pre = np.asarray([0, 1, 2, 3, 6, 4], dtype=np.int32)
    post = np.asarray([2, 3, 4, 5, 4, 6], dtype=np.int32)
    weights = np.asarray([2.0, 2.0, 3.0, 3.0, 1.0, -1.0], dtype=np.float64)
    subgraph = Subgraph(
        flywire_ids=np.arange(1001, 1008, dtype=np.int64),
        pre=pre,
        post=post,
        weights=weights,
        seed_indices=np.arange(7, dtype=np.int32),
        mn9_index=None,
        hops=0,
    )
    return FBSubcircuit(
        subgraph=subgraph,
        pn_indices=np.asarray([0, 1], dtype=np.int32),
        kc_indices=np.asarray([2, 3], dtype=np.int32),
        mbon_indices=np.asarray([4, 5], dtype=np.int32),
        dan_indices=np.asarray([6], dtype=np.int32),
        mbon_compartment=np.asarray([0, 0], dtype=np.int32),
        dan_compartment=np.asarray([0], dtype=np.int32),
        n_compartments=1,
    )


def test_spiking_core_query_and_calibration_contract():
    core = SpikingCore(
        tiny_fb(),
        SpikingConfig(
            duration_ms=20.0,
            codegen_target="numpy",
            max_pn_rate_hz=200.0,
            poisson_weight_mv=100.0,
            w_syn_mv=1.0,
            tau_rec_ms=1000.0,
        ),
    )
    pattern = np.zeros(256, dtype=np.float64)
    pattern[0] = 1.0
    result = core.query(pattern)
    assert result["mbon_counts"].shape == (2,)
    assert result["mbon_population_hz"] >= 0.0
    assert result["wall_ms"] >= 0.0

    core.calibrate([(10.0, 0), (20.0, 0), (100.0, 1), (110.0, 1)])
    assert core.valence_from_rate(10.0) > core.valence_from_rate(110.0)
    core.anchor_neutral(15.0)
    assert np.isclose(core.valence_from_rate(15.0), 0.5)
    core.recover(1000.0)
    assert np.all(np.isfinite(core.plastic_synapses.w[:]))


def test_spiking_core_rejects_wrong_pattern_shape():
    core = SpikingCore(tiny_fb(), SpikingConfig(duration_ms=1.0, codegen_target="numpy"))
    with pytest.raises(ValueError, match="256"):
        core.query(np.zeros(10))

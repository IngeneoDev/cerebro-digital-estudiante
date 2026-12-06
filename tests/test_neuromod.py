from estudiante.neuromod import NeuromodState


def test_neuromodulators_track_failure_surprise_and_uncertainty():
    state = NeuromodState()
    for _ in range(5):
        state.update(reward=-1.0, expected_risk=0.2, recent_failure_rate=0.8, uncertainty=0.7, novelty=0.9)
    assert 0.0 <= state.da <= 1.0
    assert state.ht5 > 0.0
    assert state.ne > 0.0
    assert state.ach > 0.0
    assert state.verification_required
    assert state.evidence_k >= 3
    assert state.write_gain >= 0.5

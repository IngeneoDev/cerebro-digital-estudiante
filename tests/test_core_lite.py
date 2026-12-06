import numpy as np

from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.encode import encode_action_signature


def patterns():
    punished = encode_action_signature(
        "gmail.label",
        "apply_label",
        {"rule": "sender_domain", "bucket": "newsletters"},
        ["inbox", "bulk"],
    )
    other = encode_action_signature(
        "blender.render",
        "render",
        {"engine": "CYCLES", "resolution": 320},
        ["cpu"],
    )
    return punished, other


def test_punishment_moves_valence_negative_and_recovers():
    core = LiteCore()
    punished, _ = patterns()
    assert np.isclose(core.valence(punished), 0.5)

    after_punishment = core.punish(punished, compartment=0)
    assert after_punishment < 0.35

    core.decay(25_000.0)
    assert abs(core.valence(punished) - 0.5) < 0.02


def test_verified_reward_reinforces_pattern_and_decays():
    core = LiteCore()
    rewarded, _ = patterns()
    assert np.isclose(core.valence(rewarded), 0.5)

    after_reward = core.reinforce(rewarded, compartment=0)
    assert after_reward > 0.55

    core.decay(25_000.0)
    assert abs(core.valence(rewarded) - 0.5) < 0.02


def test_punishment_does_not_contaminate_distinct_pattern():
    core = LiteCore()
    punished, other = patterns()
    assert len(set(core.active_kc(punished)) & set(core.active_kc(other))) == 0

    before = core.valence(other)
    core.punish(punished, compartment=0)
    after = core.valence(other)
    assert abs(after - before) < 1e-12


def test_recovery_is_gradual():
    core = LiteCore()
    punished, _ = patterns()
    core.punish(punished, compartment=0)
    depressed = core.valence(punished)

    core.decay(100.0)
    early = core.valence(punished)
    core.decay(24_900.0)
    late = core.valence(punished)

    assert depressed < early < late
    assert abs(late - 0.5) < 0.02


def test_same_seed_reproduces_codes_and_valence():
    first = LiteCore(LiteConfig(seed=7))
    second = LiteCore(LiteConfig(seed=7))
    punished, other = patterns()
    np.testing.assert_array_equal(first.active_kc(punished), second.active_kc(punished))
    np.testing.assert_array_equal(first.active_kc(other), second.active_kc(other))
    assert first.valence(punished) == second.valence(punished)

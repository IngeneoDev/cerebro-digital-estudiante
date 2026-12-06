import numpy as np

from estudiante.encode import encode_action_signature, encode_features


def test_encode_is_deterministic_and_normalized():
    first = encode_action_signature(
        "gmail.label",
        "apply_label",
        {"rule": "sender_domain", "bucket": "newsletters"},
        ["inbox", "bulk"],
    )
    second = encode_action_signature(
        "gmail.label",
        "apply_label",
        {"bucket": "newsletters", "rule": "sender_domain"},
        ["bulk", "inbox"],
    )
    assert first.shape == (256,)
    np.testing.assert_array_equal(first, second)
    assert np.isclose(np.linalg.norm(first), 1.0)


def test_distinct_signatures_produce_distinct_vectors():
    first = encode_action_signature("blender.render", "render", {"engine": "CYCLES"}, ["cpu"])
    second = encode_action_signature("fs.organize", "move", {"ext": "pdf"}, ["sandbox"])
    assert not np.array_equal(first, second)


def test_invalid_dimensions_are_rejected():
    try:
        encode_features(["a"], dimensions=0)
    except ValueError:
        pass
    else:
        raise AssertionError("dimensions=0 debe fallar")

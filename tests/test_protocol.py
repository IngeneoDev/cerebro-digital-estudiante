import json

import numpy as np
import pytest

from estudiante.protocol import ActionSignature, Duda, Registro, Respuesta, dumps


def signature():
    return ActionSignature(
        tool="gmail.label",
        op="apply_label",
        params={"rule": "sender_domain", "bucket": "newsletters"},
        context_tags=("inbox", "bulk"),
    )


def test_action_signature_is_canonical_and_encodable():
    first = signature()
    second = ActionSignature.from_dict(first.to_dict())
    assert first.canonical_json() == second.canonical_json()
    assert first.feature_vector().shape == (256,)
    assert np.isclose(np.linalg.norm(first.feature_vector()), 1.0)
    assert json.loads(dumps(Duda("¿Qué variable manda?", 0.7)))["type"] == "DUDA"


def test_private_email_fields_are_rejected():
    with pytest.raises(ValueError, match="privado"):
        ActionSignature("gmail.read", "get", {"body": "contenido privado"})


def test_response_and_record_validation():
    with pytest.raises(ValueError):
        Respuesta(risk=1.2, confidence=0.5, evidence=[], advice="x")
    with pytest.raises(ValueError, match="200"):
        Respuesta(risk=0.5, confidence=0.5, evidence=[], advice=" ".join(["x"] * 201))
    with pytest.raises(ValueError, match="corto"):
        Registro("t1", signature(), "fail", error_detail="x" * 241)

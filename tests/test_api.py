import pytest

from estudiante.api import Estudiante
from estudiante.protocol import ActionSignature, Registro


class FakeSpikingCore:
    def __init__(self):
        self.calibrator = object()
        self.punished = False
        self.punish_calls = 0

    def valence(self, pattern):
        return (0.2 if self.punished else 0.5), {"mbon_population_hz": 10.0}

    def punish(self, pattern, compartment):
        self.punished = True
        self.punish_calls += 1

    def recover(self, duration_ms):
        return None


def action():
    return ActionSignature(
        "gmail.label",
        "apply_label",
        {"rule": "sender_domain", "bucket": "newsletters"},
        ("inbox", "bulk"),
    )


@pytest.mark.parametrize("backend", ["C0", "C1", "C2", "C3", "C4"])
def test_common_api_contract_for_all_backends(tmp_path, backend):
    fake = FakeSpikingCore()
    estudiante = Estudiante(tmp_path / f"{backend}.db", backend=backend, spiking_core=fake)
    signature = action()
    response = estudiante.consult("T1", signature)
    assert 0.0 <= response.risk <= 1.0
    assert 0.0 <= response.confidence <= 1.0
    assert estudiante.backend.name == backend

    episode_id = estudiante.record(
        Registro(
            task_id="T1",
            action_signature=signature,
            outcome="fail",
            error_class="wrong_label",
            error_detail="regla demasiado amplia",
            cause_hypothesis="mezcla boletines y facturas",
            verified_by_retry=True,
            reward=-1.0,
            master_tokens=100,
        )
    )
    after = estudiante.consult("T1", signature)
    if backend == "C0":
        assert after.risk == 0.5
    elif backend in {"C1", "C2"}:
        assert after.risk > 0.6
    elif backend == "C3":
        assert after.risk > 0.6
    else:
        assert after.risk > 0.6 and fake.punish_calls == 1

    assert estudiante.memory.list_lessons()[0].status == "verificada"
    assert estudiante.ask("¿Qué variable manda?", 0.7).uncertainty == 0.7
    assert estudiante.correct(episode_id, "permisos").new_cause == "permisos"
    estudiante.close()


def test_unverified_episode_does_not_trigger_plasticity(tmp_path):
    fake = FakeSpikingCore()
    estudiante = Estudiante(tmp_path / "unverified.db", backend="C4", spiking_core=fake)
    estudiante.record(
        Registro(
            task_id="T1",
            action_signature=action(),
            outcome="fail",
            error_class="wrong_label",
            cause_hypothesis="hipótesis",
            verified_by_retry=False,
            reward=-1.0,
        )
    )
    assert fake.punish_calls == 0
    assert estudiante.memory.list_lessons()[0].status == "hipotesis"
    estudiante.close()

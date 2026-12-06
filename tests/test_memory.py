from estudiante.memory import Memory
from estudiante.protocol import ActionSignature, Registro


def test_sqlite_memory_roundtrip_and_privacy(tmp_path):
    memory = Memory(tmp_path / "estudiante.db")
    memory.add_task("T1", family="gmail", variant=1)
    action = ActionSignature("gmail.label", "apply_label", {"bucket": "newsletters"}, ("inbox",))
    registro = Registro(
        task_id="T1",
        action_signature=action,
        outcome="fail",
        error_class="wrong_label",
        error_detail="regla por dominio demasiado amplia",
        cause_hypothesis="mezcla boletines con facturas",
        verified_by_retry=True,
        reward=-1.0,
        master_tokens=120,
    )
    episode_id = memory.add_episode(registro, action.feature_vector())
    episode = memory.get_episode(episode_id)
    assert episode is not None
    assert episode.verified and episode.failed
    assert episode.features.shape == (256,)
    assert memory.find_by_signature(action)[0].id == episode_id
    assert "body" not in episode.action_signature.canonical_json()

    lesson_id = memory.add_lesson([episode_id], "usar List-Unsubscribe", "verificada")
    assert memory.list_lessons()[0].id == lesson_id
    memory.correct_episode(episode_id, "la causa era el alcance de permisos")
    assert memory.get_episode(episode_id).cause_hypothesis == "la causa era el alcance de permisos"

    memory.log_neuromod({"da": 0.2, "ht5": 0.3, "ne": 0.4, "ach": 0.5})
    assert memory.latest_neuromod()["ach"] == 0.5
    memory.add_run(
        run_id="r1",
        condition="C3",
        task_id="T1",
        seed=0,
        success=1,
        attempts=2,
        repeated_errors=0,
        master_tokens=120,
        consult_ms=1.5,
    )
    assert memory.list_runs()[0].condition == "C3"
    memory.close()

from estudiante.web_service import BrainService


def test_snapshot_includes_more_than_dashboard_30_episode_cap(tmp_path):
    from estudiante.protocol import ActionSignature, Registro
    service = BrainService(tmp_path)
    client = service.get('C3')
    signature = ActionSignature('test.tool', 'test_op', {}, ())
    client.memory.add_task('T12', 'test')
    for _ in range(35):
        client.memory.add_episode(Registro(task_id='T12', action_signature=signature, outcome='ok',
                                           error_class='', error_detail='', cause_hypothesis='',
                                           verified_by_retry=False, reward=1.0, master_tokens=0),
                                  signature.feature_vector())
    assert len(service.state('C3')['episodes']) == 30
    assert len(service.brain_snapshot('C3', limit=100)['episodes']) == 35
    assert len(service.brain_snapshot('C3', limit=5)['episodes']) == 5

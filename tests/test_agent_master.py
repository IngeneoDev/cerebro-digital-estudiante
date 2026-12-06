import json
from webapp import app


def test_agent_master_is_independent_blender_execution(tmp_path, monkeypatch):
    from estudiante.web_service import BrainService

    service = BrainService(tmp_path)
    monkeypatch.setattr('webapp.service', service)
    try:
        result = service.run_agent_master()
        assert result['event']['status'] == 'completed'
        assert result['master']['available'] is True
        assert result['master']['metadata']['editor'] == 'agente_maestro_blender'
        assert result['master']['verification']['passed'] is True
        master_image = tmp_path / 'workspaces/MASTER/T12/T12_v1/cr7.png'
        assert master_image.is_file()
        assert master_image.stat().st_size > 10000
        with app.test_client() as client:
            assert client.get('/artifacts/MASTER/T12/T12_v1/cr7.png').status_code == 200
            state = client.get('/api/state?backend=C3').get_json()
            assert state['agent_master']['metadata']['editor'] == 'agente_maestro_blender'
            student = service.run(backend='C3', task_id='T12', variant=1, plan_mode='safe', instruction='Ejecutar el modelo del Estudiante')
            state = student['state']
            assert state['cr7']['available'] is True
            assert state['agent_master']['image'] != state['cr7']['image']
    finally:
        service.close()

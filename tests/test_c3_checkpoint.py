from pathlib import Path
import zipfile
import numpy as np
import pytest
from estudiante.web_service import BrainService
from estudiante.persistence.checkpoint import export_c3,restore_c3,ARRAYS


def test_checkpoint_exact_state_and_no_overwrite(tmp_path):
    service=BrainService(tmp_path/'live'); c=service.get('C3')
    service.brain_teach(task_id='T12',tool='blender.cr7',op='test',outcome='ok',cause='prueba',verified=True,agent='test',model='test',external_id='checkpoint-test')
    c.backend.core.grow(32); c.backend.core.kc_trace[42]=0.33; c.neuromod.ach=0.4; c._last_risk['T12']=0.123
    with service._run_lock,service._lock:
        export_c3(c,tmp_path/'snapshot.zip')
    with pytest.raises(FileExistsError): export_c3(c,tmp_path/'snapshot.zip')
    restored=restore_c3(tmp_path/'snapshot.zip',tmp_path/'restore'/'c3.sqlite')
    try:
        assert restored.memory.get_episode(1).cause_hypothesis=='prueba'
        assert restored.backend.core.config==c.backend.core.config
        for n in ARRAYS: np.testing.assert_array_equal(getattr(restored.backend.core,n),getattr(c.backend.core,n))
        assert restored._last_risk==c._last_risk and restored.neuromod.to_dict()==c.neuromod.to_dict()
        assert restored.backend.core.valence(c.memory.get_episode(1).features)==c.backend.core.valence(c.memory.get_episode(1).features)
        with pytest.raises(FileExistsError): restore_c3(tmp_path/'snapshot.zip',tmp_path/'restore'/'c3.sqlite')
    finally: restored.close();service.close()


def test_tampered_archive_is_rejected(tmp_path):
    service=BrainService(tmp_path/'live'); c=service.get('C3'); export_c3(c,tmp_path/'s.zip')
    with zipfile.ZipFile(tmp_path/'s.zip') as z: parts={n:z.read(n) for n in z.namelist()}
    parts['state.json']=parts['state.json']+b' '
    with zipfile.ZipFile(tmp_path/'tampered.zip','w') as z:
        for n,v in parts.items(): z.writestr(n,v)
    with pytest.raises(ValueError,match='Hash'): restore_c3(tmp_path/'tampered.zip',tmp_path/'out.sqlite')
    assert not (tmp_path/'out.sqlite').exists();service.close()


def test_service_checkpoint_isolated_restoration_preserves_exact_risk(tmp_path):
    from estudiante.persistence.checkpoint import export_service_c3, restore_service_c3
    from estudiante.protocol import ActionSignature
    service=BrainService(tmp_path/'live_service')
    service.brain_teach(task_id='T12',tool='blender.cr7',op='test',outcome='fail',cause='fallo comprobado',verified=True,agent='test',model='test',external_id='iso-test')
    source=service.get('C3'); source.backend.core.grow(32)
    pattern=ActionSignature('blender.cr7','test',{},()).feature_vector()
    source.backend.core.punish(pattern); source._last_risk['T12']=0.111
    before=source.backend.core.valence(pattern)
    export_service_c3(service,tmp_path/'service-checkpoint.zip')
    isolated=BrainService(tmp_path/'isolated_service'); restored=restore_service_c3(isolated,tmp_path/'service-checkpoint.zip')
    try:
        assert restored.backend.core.valence(pattern)==before
        assert isolated.get('C3') is restored
        assert isolated.brain_snapshot('C3')['metrics']['episodes']==1
        assert isolated.brain_snapshot('C3')['episodes'][0]['cause_hypothesis']=='fallo comprobado'
        with pytest.raises(FileExistsError): restore_service_c3(isolated,tmp_path/'service-checkpoint.zip')
    finally:
        service.close(); isolated.close()

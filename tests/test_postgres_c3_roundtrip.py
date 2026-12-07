import os,uuid
import numpy as np
import pytest
psycopg=pytest.importorskip('psycopg')
from estudiante.web_service import BrainService
from estudiante.persistence.checkpoint import ARRAYS
from estudiante.persistence.postgres_c3 import save_service_checkpoint,restore_service_checkpoint
from estudiante.persistence.postgres_checkpoint import store_checkpoint


def test_c3_checkpoint_postgres_roundtrip(tmp_path):
    dsn=os.environ.get('ESTUDIANTE_TEST_PG_DSN')
    if not dsn: pytest.skip('Se requiere PostgreSQL de pruebas')
    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            conn.execute('CREATE SCHEMA IF NOT EXISTS estudante_staging')
            conn.execute('''CREATE TABLE IF NOT EXISTS estudante_staging.checkpoints
                         (checkpoint_id TEXT PRIMARY KEY,source TEXT NOT NULL,kind TEXT NOT NULL,
                          sha256 TEXT NOT NULL,payload BYTEA NOT NULL,metadata JSONB NOT NULL)''')
        key='test-c3-'+str(uuid.uuid4()); live=BrainService(tmp_path/'live')
        live.brain_teach(task_id='T12',tool='blender.cr7',op='test',outcome='ok',cause='verified test',verified=True,agent='test',model='test',external_id='unique-test')
        c=live.get('C3');c.backend.core.grow(32);c.backend.core.kc_trace[5]=.42;c.neuromod.ach=.3;c._last_risk['T12']=.12
        arrays={n:getattr(c.backend.core,n).copy() for n in ARRAYS}; cfg=c.backend.core.config; state=c.neuromod.to_dict()
        a=save_service_checkpoint(conn,live,key)
        import time
        time.sleep(2.1)  # detect ZIP timestamps that break idempotency between retries
        b=save_service_checkpoint(conn,live,key)
        assert a['added'] and not b['added'] and a['sha256']==b['sha256']
        live.close()
        target=BrainService(tmp_path/'restored'); d=restore_service_checkpoint(conn,target,key)
        try:
            assert d.backend.core.config==cfg and d.neuromod.to_dict()==state and d._last_risk['T12']==.12
            assert d.memory.get_episode(1).cause_hypothesis=='verified test'
            for n in ARRAYS: np.testing.assert_array_equal(getattr(d.backend.core,n),arrays[n])
            with pytest.raises(FileExistsError):restore_service_checkpoint(conn,target,key)
        finally: target.close()
        partial=key+'-partial';store_checkpoint(conn,partial,'test','partial_api_export',b'{}',{})
        empty=BrainService(tmp_path/'empty')
        with pytest.raises(ValueError,match='no es un checkpoint exacto'):restore_service_checkpoint(conn,empty,partial)
        empty.close()

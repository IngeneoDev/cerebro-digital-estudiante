import os
import pytest
psycopg=pytest.importorskip('psycopg')
from estudiante.persistence.prototype import setup, append_event, list_events, put_file

@pytest.fixture
def conn():
    dsn=os.environ.get('ESTUDIANTE_TEST_PG_DSN')
    if not dsn: pytest.skip('Se requiere ESTUDIANTE_TEST_PG_DSN para prueba real de PostgreSQL')
    with psycopg.connect(dsn) as c:
        setup(c)
        yield c

def test_history_idempotence_and_guard(conn, tmp_path):
    import uuid
    eid=str(uuid.uuid4()); exp='experiment-'+eid
    f=tmp_path/'render.png'; f.write_bytes(b'contenido-de-prueba')
    artifact=put_file(tmp_path/'objects', f)
    assert put_file(tmp_path/'objects',f)==artifact
    proposal=dict(event_id=eid, experiment_id=exp, event_type='proposal', actor='local-test', payload={'baseline':artifact})
    a=append_event(conn,**proposal); b=append_event(conn,**proposal)
    assert a['added'] and not b['added'] and a['seq']==b['seq']
    with pytest.raises(ValueError): append_event(conn,**{**proposal,'payload':{'changed':True}})
    with pytest.raises(ValueError): append_event(conn,event_id=eid+'-bad',experiment_id=exp,event_type='verification',actor='test',payload={'decision':'approved','structural_pass':True})
    with pytest.raises(ValueError): append_event(conn,event_id=eid+'-k',experiment_id=exp,event_type='knowledge',actor='test',payload={})
    append_event(conn,event_id=eid+'-verify',experiment_id=exp,event_type='verification',actor='reviewer',payload={'decision':'approved','structural_pass':True,'visual_pass':True,'baseline_sha256':'a'*64,'candidate_sha256':'b'*64,'reviewer':'human-test','visual_evidence':'local/test.png'})
    assert [x[2] for x in list_events(conn,exp)]==['proposal','verification']
    with pytest.raises(psycopg.Error):
        with conn.transaction(): conn.execute('DELETE FROM experiment_events WHERE event_id=%s',(eid,))

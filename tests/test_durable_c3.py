import os,uuid,concurrent.futures
import pytest
psycopg=pytest.importorskip('psycopg')
from estudiante.persistence.durable_c3 import initialize,run

@pytest.fixture
def dsn():
    value=os.environ.get('ESTUDIANTE_TEST_PG_DSN')
    if not value: pytest.skip('Se requiere PostgreSQL de pruebas')
    with psycopg.connect(value,autocommit=True) as c:
        with c.transaction():
            c.execute('CREATE SCHEMA IF NOT EXISTS estudante_staging')
            c.execute('''CREATE TABLE IF NOT EXISTS estudante_staging.checkpoints(checkpoint_id TEXT PRIMARY KEY,source TEXT NOT NULL,kind TEXT NOT NULL,sha256 TEXT NOT NULL,payload BYTEA NOT NULL,metadata JSONB NOT NULL)''')
            c.execute('''CREATE TABLE IF NOT EXISTS estudante_staging.c3_heads(namespace TEXT PRIMARY KEY,version BIGINT NOT NULL,checkpoint_id TEXT)''')
            c.execute("ALTER TABLE estudante_staging.c3_heads ADD COLUMN IF NOT EXISTS origin TEXT NOT NULL DEFAULT 'new'")
            c.execute('''CREATE TABLE IF NOT EXISTS estudante_staging.c3_idempotency(namespace TEXT NOT NULL,external_id TEXT NOT NULL,fingerprint TEXT NOT NULL,episode_id BIGINT NOT NULL,PRIMARY KEY(namespace,external_id))''')
    return value


def teach_args(ext):
    return dict(task_id='T12',tool='test',op='durability',outcome='ok',cause='test',verified=False,agent='tester',model='test',external_id=ext)


def test_restart_idempotency_and_no_promotion(dsn):
    ns='test-'+uuid.uuid4().hex
    with psycopg.connect(dsn,autocommit=True) as c:
        assert initialize(c,ns) and not initialize(c,ns)
        a=run(c,ns,'teach',**teach_args('unique')); assert a['version']==1 and a['result']['added']
        b=run(c,ns,'teach',**teach_args('unique')); assert b['version']==1 and not b['result']['added']
        with pytest.raises(ValueError): run(c,ns,'teach',**{**teach_args('other'),'verified':True})
        with pytest.raises(ValueError,match='contenido diferente'): run(c,ns,'teach',**{**teach_args('unique'),'cause':'otro resultado'})
    # Nuevas conexiones simulan reinicio del cliente; la DB mantiene el estado.
    with psycopg.connect(dsn,autocommit=True) as c:
        z=run(c,ns,'snapshot'); assert z['version']==1 and z['result']['metrics']['episodes']==1
        assert z['result']['episodes'][0]['verified'] is False


def test_concurrent_writers_and_same_id(dsn):
    ns='test-'+uuid.uuid4().hex
    with psycopg.connect(dsn,autocommit=True) as c:initialize(c,ns)
    def add():
        with psycopg.connect(dsn,autocommit=True) as c:return run(c,ns,'teach',**teach_args('same-id'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        values=list(pool.map(lambda _:add(),range(2)))
    assert sum(v['result']['added'] for v in values)==1
    with psycopg.connect(dsn,autocommit=True) as c:
        z=run(c,ns,'snapshot');assert z['version']==1 and z['result']['metrics']['episodes']==1


def test_missing_head_and_non_autocommit_are_rejected(dsn):
    with psycopg.connect(dsn,autocommit=True) as c:
        with pytest.raises(ValueError,match='no inicializado'):run(c,'unknown-'+uuid.uuid4().hex,'snapshot')
    with psycopg.connect(dsn) as c:
        with pytest.raises(ValueError,match='autocommit'):initialize(c,'unusable')


def test_failed_checkpoint_rolls_back_entire_operation(dsn,monkeypatch):
    import estudiante.persistence.durable_c3 as mod
    ns='test-'+uuid.uuid4().hex
    with psycopg.connect(dsn,autocommit=True) as c:
        initialize(c,ns)
        def fail(*a,**kw):raise RuntimeError('storage unavailable')
        monkeypatch.setattr(mod,'save_service_checkpoint',fail)
        with pytest.raises(RuntimeError,match='storage unavailable'):
            run(c,ns,'teach',**teach_args('fail-to-save'))
        snapshot=run(c,ns,'snapshot')
        assert snapshot['version']==0 and snapshot['result']['metrics']['episodes']==0
        assert c.execute('SELECT count(*) FROM estudante_staging.c3_idempotency WHERE namespace=%s',(ns,)).fetchone()[0]==0


def test_initialize_from_partial_is_explicit_and_not_exact(dsn):
    from estudiante.persistence.durable_c3 import initialize_from_partial
    ns='test-'+uuid.uuid4().hex
    record={'schema':'estudiante.brain.expertise.v1','episodes':[{'id':5,'task_id':'T12','ts':'2026-01-01','action':{'tool':'blender.cr7','op':'test','params':{},'context_tags':[]},'outcome':'partial','error_class':'','error_detail':'','cause_hypothesis':'propuesta','verified':False,'reward':-1,'master_tokens':0}], 'lessons':[{'id':7,'episode_ids':[5],'rule':'revisar','status':'hipotesis','created_at':'2026-01-01'}], 'contributions':[{'id':8,'episode_id':5,'agent':'test','model':'test','kind':'hypothesis','external_id':'old','prompt':'','detail':'','evidence':{'proof':False},'created_at':'2026-01-01'}]}
    evolution={'schema':'estudiante.brain.evolution.v1','backend':'C3','mutations':[],'architecture':{'version':1,'kc_added':0,'kc_per_pattern':8,'profile':{}},'core':{'n_kc':2000}}
    with psycopg.connect(dsn,autocommit=True) as c:
        with pytest.raises(ValueError,match='aceptación'):initialize_from_partial(c,ns,record,evolution)
        info=initialize_from_partial(c,ns,record,evolution,accept_partial=True)
        assert not info['exact_original_weights'] and info['episodes']==1
        assert run(c,ns,'snapshot')['result']['episodes'][0]['id']==5
        with pytest.raises(FileExistsError):initialize_from_partial(c,ns,record,evolution,accept_partial=True)
        with pytest.raises(ValueError,match='histórico'):run(c,ns,'teach',**teach_args('old'))

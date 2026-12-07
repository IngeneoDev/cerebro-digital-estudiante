import os,uuid
import pytest
psycopg=pytest.importorskip('psycopg')
from estudiante.persistence.postgres_checkpoint import store_checkpoint,read_checkpoint

@pytest.fixture
def conn():
    dsn=os.environ.get('ESTUDIANTE_TEST_PG_DSN')
    if not dsn: pytest.skip('Requiere PostgreSQL de pruebas')
    with psycopg.connect(dsn) as c:
        with c.transaction():
            c.execute('CREATE SCHEMA IF NOT EXISTS estudante_staging')
            c.execute('''CREATE TABLE IF NOT EXISTS estudante_staging.checkpoints (
                checkpoint_id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL,
                sha256 TEXT NOT NULL, payload BYTEA NOT NULL, metadata JSONB NOT NULL)''')
        yield c

def test_save_read_idempotency_and_collision(conn):
    key=str(uuid.uuid4()); payload=b'checkpoint local de pruebas'; meta={'verified':False}
    a=store_checkpoint(conn,key,'test','partial_api_export',payload,meta)
    b=store_checkpoint(conn,key,'test','partial_api_export',payload,meta)
    assert a['added'] and not b['added'] and a['sha256']==b['sha256']
    assert read_checkpoint(conn,key)['payload']==payload
    with pytest.raises(ValueError): store_checkpoint(conn,key,'test','partial_api_export',b'cambiado',meta)
    with pytest.raises(ValueError): store_checkpoint(conn,'x','test','full_production_backup',payload,meta)

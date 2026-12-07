"""Transferencia manual C3 ↔ PostgreSQL, todavía sin conexión a Flask o MCP.

La conexión debe ser de un rol privado. No almacena credenciales y no sirve
como sincronización automática ni captura datos de un proceso remoto.
"""
from pathlib import Path
import tempfile
from estudiante.persistence.checkpoint import export_service_c3, restore_service_c3
from estudiante.persistence.postgres_checkpoint import store_checkpoint, read_checkpoint


def save_service_checkpoint(conn, service, checkpoint_id):
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'checkpoint.zip'
        manifest=export_service_c3(service,path)
        return store_checkpoint(conn,checkpoint_id,'brain-service-c3','c3_exact_checkpoint',path.read_bytes(),
                                {'format':manifest['format'],'excludes':manifest['excludes']})


def restore_service_checkpoint(conn, service, checkpoint_id):
    record=read_checkpoint(conn,checkpoint_id)
    if record['kind']!='c3_exact_checkpoint' or record['metadata'].get('format')!='estudiante-c3-checkpoint-v1':
        raise ValueError('La copia no es un checkpoint exacto C3 compatible')
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'checkpoint.zip'
        path.write_bytes(record['payload'])
        return restore_service_c3(service,path)

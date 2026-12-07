"""Almacén de checkpoints de staging. No habilita el backend de producción."""
from __future__ import annotations
import hashlib
from psycopg.types.json import Jsonb

MAX_BYTES=20*1024*1024
KINDS={'partial_api_export','c3_exact_checkpoint'}


def store_checkpoint(conn, checkpoint_id, source, kind, payload, metadata):
    if not isinstance(checkpoint_id,str) or not 0<len(checkpoint_id)<=200 or not isinstance(source,str) or not source:
        raise ValueError('Identificador y fuente requeridos')
    if kind not in KINDS or not isinstance(payload,bytes) or not 0<len(payload)<=MAX_BYTES or not isinstance(metadata,dict):
        raise ValueError('Tipo, datos o metadatos inválidos')
    digest=hashlib.sha256(payload).hexdigest()
    with conn.transaction():
        result=conn.execute('''INSERT INTO estudante_staging.checkpoints(checkpoint_id,source,kind,sha256,payload,metadata)
                               VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (checkpoint_id) DO NOTHING RETURNING checkpoint_id''',
                            (checkpoint_id,source,kind,digest,payload,Jsonb(metadata))).fetchone()
        if result: return {'added':True,'sha256':digest}
        old=conn.execute('SELECT source,kind,sha256,metadata FROM estudante_staging.checkpoints WHERE checkpoint_id=%s',(checkpoint_id,)).fetchone()
        if old != (source,kind,digest,metadata): raise ValueError('Identificador ya usado con contenido diferente')
        return {'added':False,'sha256':digest}


def read_checkpoint(conn, checkpoint_id):
    row=conn.execute('SELECT source,kind,sha256,payload,metadata FROM estudante_staging.checkpoints WHERE checkpoint_id=%s',(checkpoint_id,)).fetchone()
    if row is None: raise KeyError(checkpoint_id)
    source,kind,digest,payload,metadata=row; data=bytes(payload)
    if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('Checksum de checkpoint inválido')
    return {'source':source,'kind':kind,'sha256':digest,'payload':data,'metadata':metadata}

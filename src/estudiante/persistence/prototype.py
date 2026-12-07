"""Prototipo local independiente; no conectado al servicio de producción.

El cierre de aceptación modela requisitos de evidencia; NO comprueba autenticidad,
calidad artística, permisos de usuario o existencia de los hashes fuera de este proceso.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
import tempfile

import psycopg
from psycopg.types.json import Jsonb

SCHEMA = Path(__file__).with_name('schema.sql')
KINDS = {'proposal', 'execution', 'evidence', 'verification', 'knowledge'}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def setup(conn):
    with conn.transaction():
        conn.execute(SCHEMA.read_text(encoding='utf-8'))


def append_event(conn, *, event_id, experiment_id, event_type, actor, payload):
    if not all(isinstance(v, str) and v.strip() for v in (event_id, experiment_id, actor)):
        raise ValueError('Identificador, experimento y actor son obligatorios')
    if event_type not in KINDS or not isinstance(payload, dict):
        raise ValueError('Tipo o contenido inválido')
    if event_type == 'knowledge':
        raise ValueError('La consolidación se reserva a un flujo autenticado futuro')
    if event_type == 'verification' and payload.get('decision') == 'approved':
        if not (payload.get('structural_pass') is True and payload.get('visual_pass') is True
                and isinstance(payload.get('baseline_sha256'), str)
                and re.fullmatch(r'[0-9a-f]{64}', payload['baseline_sha256']) is not None
                and isinstance(payload.get('candidate_sha256'), str)
                and re.fullmatch(r'[0-9a-f]{64}', payload['candidate_sha256']) is not None
                and payload['baseline_sha256'] != payload['candidate_sha256']
                and payload.get('reviewer') and payload.get('visual_evidence')):
            raise ValueError('Aprobación requiere revisión estructural y visual y evidencia A/B')
    record = {'event_id':event_id, 'experiment_id':experiment_id, 'event_type':event_type, 'actor':actor, 'payload':payload}
    digest = hashlib.sha256(canonical(record)).hexdigest()
    with conn.transaction():
        row = conn.execute('''INSERT INTO experiment_events(event_id,experiment_id,event_type,actor,payload,fingerprint)
                              VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(event_id) DO NOTHING RETURNING seq''',
                           (event_id,experiment_id,event_type,actor,Jsonb(payload),digest)).fetchone()
        if row:
            return {'seq':row[0], 'added':True, 'fingerprint':digest}
        existing = conn.execute('SELECT seq,fingerprint FROM experiment_events WHERE event_id=%s', (event_id,)).fetchone()
        if existing[1] != digest:
            raise ValueError('external_id reutilizado con contenido distinto')
        return {'seq':existing[0], 'added':False, 'fingerprint':digest}


def list_events(conn, experiment_id):
    return conn.execute('SELECT seq,event_id,event_type,actor,payload,fingerprint FROM experiment_events WHERE experiment_id=%s ORDER BY seq', (experiment_id,)).fetchall()


def put_file(root, source):
    """Content-addressed local object; no overwrite if already present."""
    root=Path(root); source=Path(source)
    digest=hashlib.sha256()
    with source.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): digest.update(chunk)
    key=digest.hexdigest(); dest=root/'sha256'/key[:2]/key; dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        fd,tmp=tempfile.mkstemp(dir=dest.parent, prefix='.upload-')
        try:
            with os.fdopen(fd,'wb') as out, source.open('rb') as src:
                for chunk in iter(lambda:src.read(1024*1024),b''): out.write(chunk)
                out.flush(); os.fsync(out.fileno())
            if hashlib.sha256(Path(tmp).read_bytes()).hexdigest()!=key:
                raise ValueError('Archivo fuente cambió durante la copia')
            try: os.link(tmp,dest)
            except FileExistsError: pass
        finally:
            os.unlink(tmp)
    if hashlib.sha256(dest.read_bytes()).hexdigest()!=key:
        raise ValueError('Objeto existente no coincide con su hash')
    return {'sha256':key,'bytes':dest.stat().st_size,'key':str(dest.relative_to(root))}

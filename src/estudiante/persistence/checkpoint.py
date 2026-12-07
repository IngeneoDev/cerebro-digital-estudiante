"""Checkpoint local C3. No publica datos ni se conecta automáticamente a producción.

El llamador debe detener todas las escrituras y mantener el bloqueo del servicio
mientras crea el checkpoint. Almacena base SQLite, estado exacto C3 y neuromod;
no almacena otros backends, artefactos, trabajos ni credenciales.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from dataclasses import asdict
from pathlib import Path
import sqlite3
import tempfile
import zipfile

import numpy as np
from estudiante.api import Estudiante
from estudiante.core_lite import LiteConfig, LiteCore
from estudiante.neuromod import NeuromodState

ARRAYS = ('pn_to_kc','kc_bias','mbon_weights','mbon_compartment','kc_trace','dan_level')
FILES = {'memory.sqlite','core.npz','state.json'}
MAX_FILE = 100 * 1024 * 1024


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def export_c3(client, output):
    """Snapshot consistente solo si el llamador bloquea mutaciones en el servicio."""
    if client.backend.name != 'C3':
        raise ValueError('Solo soporta C3')
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        db = Path(tmp)/'memory.sqlite'
        with sqlite3.connect(db) as target:
            client.memory.connection.backup(target)
            assert target.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        core = client.backend.core
        bio = io.BytesIO()
        np.savez_compressed(bio, **{name:getattr(core,name) for name in ARRAYS})
        state = {'backend':'C3','config':asdict(core.config),'neuromod':client.neuromod.to_dict(),
                 'last_risk':client._last_risk,'baseline_raw':core._baseline_raw}
        files={'memory.sqlite':db.read_bytes(),'core.npz':bio.getvalue(),
               'state.json':json.dumps(state,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf8')}
        manifest={'format':'estudiante-c3-checkpoint-v1','files':{k:{'sha256':_sha(v),'bytes':len(v)} for k,v in files.items()},
                  'excludes':['other_backends','workspace_artifacts','jobs','credentials']}
        temp=Path(tmp)/'checkpoint.zip'
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in [*files.items(), ('manifest.json', json.dumps(manifest,sort_keys=True).encode())]:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data)
        # no replace: por seguridad jamás sobrescribir un checkpoint previo
        os.link(temp, output)
    return manifest


def restore_c3(archive, db_path):
    """Restaura como cliente aislado en una ruta nueva, nunca sobre la base activa."""
    db_path=Path(db_path)
    if db_path.exists(): raise FileExistsError(db_path)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(names)!=4 or set(names)!=FILES|{'manifest.json'}:
            raise ValueError('Contenido inválido o duplicado en checkpoint')
        if any(x.file_size>MAX_FILE for x in z.infolist()): raise ValueError('Checkpoint demasiado grande')
        manifest=json.loads(z.read('manifest.json'))
        if manifest.get('format')!='estudiante-c3-checkpoint-v1' or set(manifest.get('files',{}))!=FILES:
            raise ValueError('Manifiesto inválido')
        parts={name:z.read(name) for name in FILES}
    for name,data in parts.items():
        info=manifest['files'][name]
        if len(data)!=info.get('bytes') or _sha(data)!=info.get('sha256'):
            raise ValueError('Hash o tamaño incorrecto: '+name)
    state=json.loads(parts['state.json']); cfg=LiteConfig(**state['config']); core=LiteCore(cfg)
    with np.load(io.BytesIO(parts['core.npz']),allow_pickle=False) as n:
        if set(n.files)!=set(ARRAYS): raise ValueError('Arrays incompatibles')
        for name in ARRAYS:
            value=n[name]; expected=getattr(core,name)
            if value.shape!=expected.shape or value.dtype!=expected.dtype or not np.isfinite(value).all():
                raise ValueError('Array incompatible: '+name)
            setattr(core,name,value.copy())
    if state['backend']!='C3' or state['baseline_raw'] != cfg.w0*cfg.kc_per_pattern:
        raise ValueError('Estado C3 incompatible')
    neuromod=state['neuromod']; last=state['last_risk']
    if set(neuromod)!={'da','ht5','ne','ach'} or not all(isinstance(v,(int,float)) and np.isfinite(v) and 0<=v<=1 for v in neuromod.values()):
        raise ValueError('Neuromoduladores inválidos')
    if not isinstance(last,dict) or not all(isinstance(k,str) and isinstance(v,(int,float)) and np.isfinite(v) and 0<=v<=1 for k,v in last.items()):
        raise ValueError('Últimos riesgos inválidos')
    db_path.parent.mkdir(parents=True,exist_ok=True)
    # Open exclusive prevents accidental overwrite even if another process races.
    created = False
    try:
        with db_path.open('xb') as f:
            created = True
            f.write(parts['memory.sqlite'])
        with sqlite3.connect(db_path.resolve().as_uri()+'?mode=ro',uri=True) as db:
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('SQLite corrupto')
        client=Estudiante(db_path,backend='C3',lite_config=cfg)
        client.backend.core=core; client.neuromod=NeuromodState(**neuromod); client._last_risk=last
        return client
    except Exception:
        if created:
            db_path.unlink(missing_ok=True)
        raise


def export_service_c3(service, output):
    """Bloquea operaciones del servicio durante una captura C3 local."""
    with service._run_lock:
        with service._lock:
            return export_c3(service.get('C3'), output)


def restore_service_c3(service, archive):
    """Restaurar solo a una instancia vacía; nunca reemplaza un cliente en uso.

    La base recién creada por BrainService.get() existe pero no tiene episodios: esa es la
    condición de vacío (no la mera existencia del archivo, que impedía restaurar en Render).
    """
    with service._run_lock:
        with service._lock:
            db = service._db_path('C3')
            if 'C3' in service._clients and list(service._clients['C3'].memory.list_episodes(limit=1)):
                raise FileExistsError('C3 ya tiene episodios; usar un directorio aislado nuevo')
            if db.exists():
                import sqlite3
                try:
                    with sqlite3.connect(db) as conn:
                        n = conn.execute('SELECT COUNT(*) FROM episodes').fetchone()[0]
                except Exception:
                    n = 0
                if n:
                    raise FileExistsError('C3 ya tiene episodios; usar un directorio aislado nuevo')
                # vacía: apartarla y dejar que restore_c3 escriba una base limpia
                db.unlink()
            client=restore_c3(archive, db)
            service._clients['C3']=client
            return client

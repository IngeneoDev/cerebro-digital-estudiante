"""Recuperación parcial *aislada* de la respuesta expertise de Estudiante.

No restaura estado neuronal, arquitectura, trazas ni las demás tablas SQLite.
Nunca cargar esta base sobre el servicio activo ni presentarla como clon exacto.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import numpy as np
from estudiante.memory import Memory
from estudiante.protocol import ActionSignature


def recover_expertise(expertise, db_path):
    if expertise.get('schema')!='estudiante.brain.expertise.v1':
        raise ValueError('Esquema de origen inválido')
    episodes=expertise['episodes']; lessons=expertise['lessons']; contributions=expertise['contributions']
    ids={int(e['id']) for e in episodes}
    if len(ids)!=len(episodes) or any(not set(x['episode_ids']).issubset(ids) for x in lessons) or any(c['episode_id'] not in ids for c in contributions):
        raise ValueError('Relaciones o IDs inválidos')
    path=Path(db_path);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    mem=None
    try:
        mem=Memory(path);db=mem.connection
        with db:
            tasks={e['task_id']:e['ts'] for e in episodes}
            for task_id,ts in tasks.items():
                db.execute('INSERT INTO tasks(id,family,variant,created_at) VALUES (?,?,?,?)',(task_id,'restored_from_public_expertise',1,ts))
            for e in episodes:
                action=ActionSignature.from_dict(e['action']);features=np.asarray(action.feature_vector(),dtype=np.float32)
                db.execute('''INSERT INTO episodes(id,task_id,ts,action_signature,features,outcome,error_class,error_detail,cause_hypothesis,verified,reward,master_tokens) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (e['id'],e['task_id'],e['ts'],action.canonical_json(),features.tobytes(),e['outcome'],e['error_class'],e['error_detail'],e['cause_hypothesis'],int(e['verified']),e['reward'],e['master_tokens']))
            for l in lessons:
                db.execute('INSERT INTO lessons(id,episode_ids,rule,status,created_at) VALUES (?,?,?,?,?)',(l['id'],json.dumps(l['episode_ids']),l['rule'],l['status'],l['created_at']))
            for c in contributions:
                db.execute('''INSERT INTO contributions(id,episode_id,agent,model,kind,external_id,prompt,detail,evidence,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)''',
                    (c['id'],c['episode_id'],c['agent'],c['model'],c['kind'],c['external_id'],c['prompt'],c['detail'],json.dumps(c['evidence'],ensure_ascii=False,sort_keys=True),c['created_at']))
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('SQLite inválido')
        return {'episodes':len(episodes),'lessons':len(lessons),'contributions':len(contributions),'neural_state':'NOT_RESTORED','architecture':'NOT_RESTORED','tasks_metadata':'RECONSTRUCTED'}
    except Exception:
        if mem: mem.close();mem=None
        path.unlink(missing_ok=True)
        raise
    finally:
        if mem: mem.close()

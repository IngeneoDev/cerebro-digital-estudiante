"""Prototipo transaccional: C3 respaldado en PostgreSQL por operación.

NO está conectado a Flask/MCP ni ofrece alta disponibilidad. Conserva SQLite y
núcleo C3 como checkpoints binarios, no es una migración relacional completa.
Requiere conexión dedicada autocommit, esquema privado y cuotas suficientes.
"""
from __future__ import annotations
import tempfile
import hashlib
import json
from pathlib import Path
from estudiante.web_service import BrainService
from estudiante.persistence.postgres_c3 import save_service_checkpoint, restore_service_checkpoint


def _check(conn, namespace):
    if not conn.autocommit:
        raise ValueError('Usar conexión dedicada con autocommit para transacciones explícitas')
    if not isinstance(namespace,str) or not namespace.strip() or len(namespace)>120:
        raise ValueError('Namespace inválido')


def initialize(conn, namespace):
    """Crea un cerebro NUEVO; jamás importa producción automáticamente."""
    _check(conn,namespace)
    with conn.transaction():
        # Solo inicialización: UNIQUE serializa dos inicializaciones concurrentes.
        row=conn.execute('INSERT INTO estudante_staging.c3_heads(namespace,version) VALUES (%s,0) ON CONFLICT DO NOTHING RETURNING namespace',(namespace,)).fetchone()
        if not row: return False
        with tempfile.TemporaryDirectory() as tmp:
            service=BrainService(Path(tmp)/'brain')
            try: save_service_checkpoint(conn,service,namespace+':0')
            finally: service.close()
        conn.execute('UPDATE estudante_staging.c3_heads SET checkpoint_id=%s WHERE namespace=%s',(namespace+':0',namespace))
    return True


def run(conn, namespace, operation, **args):
    """Ejecuta exclusivamente snapshot o teach con bloqueo y commit conjunto.

    Cada operación usa una raíz aislada y reconstruye exactamente el checkpoint.
    Un error cancela la transacción y no altera el head. 'teach' solo admite
    resultados NO verificados. Autorización, acceso público y Flask son externos.
    """
    _check(conn,namespace)
    if operation not in {'snapshot','teach'}: raise ValueError('Operación no permitida')
    if operation=='teach' and args.get('verified') is not False:
        raise ValueError('Este prototipo solo registra propuestas no verificadas')
    if operation=='teach' and not all(str(args.get(k,'')).strip() for k in ('agent','model','external_id')):
        raise ValueError('agent, model y external_id son obligatorios')
    with conn.transaction():
        head=conn.execute('SELECT version,checkpoint_id FROM estudante_staging.c3_heads WHERE namespace=%s FOR UPDATE',(namespace,)).fetchone()
        if head is None or not head[1]: raise ValueError('Cerebro no inicializado')
        version,checkpoint_id=head
        fingerprint = None
        if operation == 'teach':
            fingerprint = hashlib.sha256(json.dumps(args,sort_keys=True,ensure_ascii=False,separators=(',', ':'),allow_nan=False).encode('utf8')).hexdigest()
            prior = conn.execute('SELECT fingerprint FROM estudante_staging.c3_idempotency WHERE namespace=%s AND external_id=%s',(namespace,args['external_id'])).fetchone()
            if prior and prior[0] != fingerprint:
                raise ValueError('external_id reutilizado con contenido diferente')
        with tempfile.TemporaryDirectory() as tmp:
            service=BrainService(Path(tmp)/'brain')
            try:
                restore_service_checkpoint(conn,service,checkpoint_id)
                if operation=='snapshot':
                    result=service.brain_snapshot('C3',limit=int(args.get('limit',100)))
                else:
                    result=service.brain_teach(backend='C3',**args)
                    if not result.get('added') and prior is None:
                        raise ValueError('external_id histórico: contenido original no comprobable')
                    if result.get('added'):
                        next_id=namespace+':'+str(version+1)
                        save_service_checkpoint(conn,service,next_id)
                        conn.execute('INSERT INTO estudante_staging.c3_idempotency(namespace,external_id,fingerprint,episode_id) VALUES (%s,%s,%s,%s)',(namespace,args['external_id'],fingerprint,result['episode_id']))
                        conn.execute('UPDATE estudante_staging.c3_heads SET version=%s,checkpoint_id=%s WHERE namespace=%s',(version+1,next_id,namespace))
                        version+=1
            finally: service.close()
    return {'version':version,'result':result}


def initialize_from_partial(conn, namespace, expertise, evolution, *, accept_partial=False):
    """Inicializa desde API parcial; el núcleo se reconstituye, NO son pesos originales.

    Preserva campos publicados, IDs y mutaciones aplicadas observadas. Metadatos
    de tareas son reconstruidos y otras tablas, trazas y neuromod se pierden.
    El llamador debe disponer de un respaldo separado y aprobación explícita.
    """
    from estudiante.persistence.partial_recovery import recover_expertise
    from estudiante.memory import Memory
    _check(conn,namespace)
    if accept_partial is not True:
        raise ValueError('Requiere aceptación explícita de pérdida del estado no exportado')
    if evolution.get('schema')!='estudiante.brain.evolution.v1' or evolution.get('backend')!='C3':
        raise ValueError('Origen de arquitectura inválido')
    mutations=evolution.get('mutations',[])
    if not isinstance(mutations,list): raise ValueError('Mutaciones inválidas')
    with conn.transaction():
        row=conn.execute('INSERT INTO estudante_staging.c3_heads(namespace,version,origin) VALUES (%s,0,%s) ON CONFLICT DO NOTHING RETURNING namespace',(namespace,'partial_api_reconstruction')).fetchone()
        if not row: raise FileExistsError('Namespace ya existe')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'brain';service=BrainService(root)
            try:
                recover_expertise(expertise,service._db_path('C3'))
                mem=Memory(service._db_path('C3'))
                try:
                    with mem.connection as db:
                        for m in mutations:
                            if m['backend']!='C3' or m['status'] not in {'proposed','applied','rejected'} or m['kind'] not in {'neurogenesis','sparsity','cortical'}:
                                raise ValueError('Mutación de origen incompatible')
                            db.execute('INSERT INTO architecture_mutations(id,backend,kind,title,hypothesis,params,status,evidence,after_episode_id,created_at,applied_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                                (m['id'],m['backend'],m['kind'],m['title'],m['hypothesis'],json.dumps(m['params'],ensure_ascii=False,sort_keys=True),m['status'],json.dumps(m['evidence'],ensure_ascii=False,sort_keys=True),m.get('after_episode_id'),m['created_at'],m.get('applied_at')))
                        arch=evolution['architecture']
                        db.execute('INSERT INTO architecture_state(backend,version,kc_added,kc_per_pattern,profile,updated_at) VALUES (?,?,?,?,?,?)',('C3',arch['version'],arch['kc_added'],arch['kc_per_pattern'],json.dumps(arch['profile'],ensure_ascii=False,sort_keys=True),'reconstructed_from_api'))
                finally:mem.close()
                client=service.get('C3')
                expected=evolution['core']['n_kc']
                if client.backend.core.config.n_kc!=expected:
                    raise ValueError('La arquitectura reconstruida no coincide con el origen')
                save_service_checkpoint(conn,service,namespace+':0')
                summary={'episodes':len(expertise['episodes']),'lessons':len(expertise['lessons']), 'contributions':len(expertise['contributions']), 'reconstructed_n_kc':expected, 'exact_original_weights':False, 'origin':'partial_api_reconstruction'}
            finally:service.close()
        conn.execute('UPDATE estudante_staging.c3_heads SET checkpoint_id=%s WHERE namespace=%s',(namespace+':0',namespace))
    return summary

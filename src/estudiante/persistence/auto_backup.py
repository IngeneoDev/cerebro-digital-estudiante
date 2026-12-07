"""Respaldo automático C3 hacia PostgreSQL a nivel de servicio.

No sustituye la persistencia transaccional todavía. Guarda una copia íntegra del
checkpoint C3 (SQLite + arrays + neuromod) tras cada enseñanza y permite
restaurarla si la base local desaparece por un reinicio de Render.

Requisitos de seguridad:
- Solo actúa si existe ESTUDIANTE_PG_DSN. Sin esa variable no hace nada.
- No escribe credenciales en logs ni en archivos.
- La restauración solo se aplica a una instancia recién arrancada y vacía.
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

from estudiante.persistence.checkpoint import export_service_c3, restore_service_c3
from estudiante.persistence.postgres_checkpoint import read_checkpoint, store_checkpoint

DSN_ENV = "ESTUDIANTE_PG_DSN"
SOURCE = "render-auto"
KIND = "c3_exact_checkpoint"


def _connect(dsn: str):
    import psycopg

    return psycopg.connect(dsn, autocommit=False)


def _new_checkpoint_id() -> str:
    import secrets
    import time

    return f"auto-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{secrets.token_hex(6)}"


def backup_after_teach(service) -> dict | None:
    """Crea un checkpoint completo C3 y lo guarda en PostgreSQL.

    Devuelve un resumen (sin datos sensibles) o None si no hay DSN configurado.
    Los errores se propagan: nunca se ocultan fallos de respaldo.
    """
    dsn = os.environ.get(DSN_ENV, "").strip()
    if not dsn:
        return None
    with tempfile.TemporaryDirectory(prefix="estudiante-ckpt-") as tmp:
        archive = Path(tmp) / "checkpoint.zip"
        manifest = export_service_c3(service, archive)
        payload = archive.read_bytes()
        checkpoint_id = _new_checkpoint_id()
        with _connect(dsn) as conn:
            stored = store_checkpoint(
                conn,
                checkpoint_id=checkpoint_id,
                source=SOURCE,
                kind=KIND,
                payload=payload,
                metadata={"format": manifest.get("format"), "bytes": len(payload)},
            )
            pruned = prune_checkpoints(conn, keep=int(os.environ.get("ESTUDIANTE_CKPT_KEEP", "20")))
            conn.commit()
    return {"checkpoint_id": checkpoint_id, "bytes": len(payload), "sha256": stored.get("sha256"), "pruned": pruned}


def prune_checkpoints(conn, keep: int = 20) -> int:
    """Elimina checkpoints automáticos antiguos conservando los `keep` más recientes.

    La cuota gratuita de Supabase/Neon es pequeña; sin retención el respaldo
    por cada enseñanza la agotaría. Devuelve cuántos eliminó.
    """
    rows = conn.execute(
        "SELECT checkpoint_id FROM estudante_staging.checkpoints WHERE kind=%s "
        "ORDER BY checkpoint_id DESC OFFSET %s",
        (KIND, keep),
    ).fetchall()
    if not rows:
        return 0
    ids = [r[0] for r in rows]
    conn.execute("DELETE FROM estudante_staging.checkpoints WHERE checkpoint_id = ANY(%s)", (ids,))
    return len(ids)


def latest_checkpoint(conn):
    row = conn.execute(
        "SELECT checkpoint_id, source, kind, sha256, payload, metadata "
        "FROM estudante_staging.checkpoints WHERE kind=%s ORDER BY checkpoint_id DESC LIMIT 1",
        (KIND,),
    ).fetchone()
    if row is None:
        return None
    checkpoint_id, source, kind, digest, payload, metadata = row
    data = bytes(payload)
    import hashlib

    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Checksum de checkpoint inválido")
    return {"checkpoint_id": checkpoint_id, "payload": data, "metadata": metadata}


def restore_if_empty(service) -> dict:
    """Restaura el último checkpoint C3 solo si la base local no existe o está vacía."""
    dsn = os.environ.get(DSN_ENV, "").strip()
    if not dsn:
        return {"restored": False, "reason": "sin DSN configurado"}
    db = service._db_path("C3")
    if db.exists() and db.stat().st_size > 0:
        # una base recién creada por BrainService.get() también ocupa bytes: lo que importa es si tiene episodios
        try:
            with sqlite3.connect(db) as conn:
                rows = conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
            if rows:
                return {"restored": False, "reason": "base local con episodios"}
        except Exception:
            return {"restored": False, "reason": "base local existente"}
    with _connect(dsn) as conn:
        row = latest_checkpoint(conn)
    if row is None:
        return {"restored": False, "reason": "sin checkpoint remoto"}
    with tempfile.TemporaryDirectory(prefix="estudiante-restore-") as tmp:
        archive = Path(tmp) / "checkpoint.zip"
        archive.write_bytes(row["payload"])
        restore_service_c3(service, archive)
    return {"restored": True, "checkpoint_id": row["checkpoint_id"], "bytes": len(row["payload"])}

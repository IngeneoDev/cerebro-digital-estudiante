"""Pruebas del respaldo automatico C3 hacia PostgreSQL (local)."""
import json
import os
import sqlite3
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")

DSN = os.environ.get("ESTUDIANTE_TEST_PG_DSN", "")


def _reset_checkpoints():
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DELETE FROM estudante_staging.checkpoints")


@pytest.fixture()
def service(tmp_path, monkeypatch):
    from estudiante.web_service import BrainService
    monkeypatch.setenv("ESTUDIANTE_WEB_ROOT", str(tmp_path))
    monkeypatch.delenv("ESTUDIANTE_PG_DSN", raising=False)
    return BrainService(str(tmp_path))


def _teach(service, ext):
    return service.brain_teach(
        backend="C3", task_id="T12", tool="blender.cr7", op="auto_backup_test",
        params={"k": 1}, context_tags=["test"], outcome="ok",
        agent="pytest", model="local", external_id=ext,
        evidence={"verified": False},
    )


def test_without_dsn_no_backup(service):
    out = _teach(service, "AB-NO-DSN-1")
    assert out["added"] is True
    assert "backup" not in out


def test_backup_and_restore_roundtrip(tmp_path, monkeypatch):
    if not DSN:
        pytest.skip("sin DSN de pruebas")
    from estudiante.persistence.auto_backup import backup_after_teach, restore_if_empty, latest_checkpoint
    from estudiante.web_service import BrainService

    monkeypatch.setenv("ESTUDIANTE_WEB_ROOT", str(tmp_path / "a"))
    monkeypatch.setenv("ESTUDIANTE_PG_DSN", DSN)
    _reset_checkpoints()
    svc = BrainService(str(tmp_path / "a"))
    out = _teach(svc, "AB-ROUNDTRIP-001")
    assert out["added"] is True
    assert "backup" in out and "error" not in out["backup"], out.get("backup")
    ckpt = out["backup"]
    assert ckpt["bytes"] > 0 and len(ckpt["sha256"]) == 64

    # el ultimo checkpoint existe y se verifica por hash
    with psycopg.connect(DSN) as conn:
        latest = latest_checkpoint(conn)
    assert latest["checkpoint_id"] == ckpt["checkpoint_id"]

    # simular reinicio: servicio nuevo con base vacia restaura el estado
    svc2 = BrainService(str(tmp_path / "b"))
    res = restore_if_empty(svc2)
    assert res["restored"] is True
    exp = svc2.brain_expertise(backend="C3", limit=100)
    assert len(exp["episodes"]) >= 1
    assert any((ep.get("action", {}).get("op") == "auto_backup_test") for ep in exp["episodes"])


def test_restore_skips_when_local_data_exists(tmp_path, monkeypatch):
    if not DSN:
        pytest.skip("sin DSN de pruebas")
    from estudiante.persistence.auto_backup import restore_if_empty
    from estudiante.web_service import BrainService

    monkeypatch.setenv("ESTUDIANTE_WEB_ROOT", str(tmp_path / "c"))
    monkeypatch.setenv("ESTUDIANTE_PG_DSN", DSN)
    svc = BrainService(str(tmp_path / "c"))
    _teach(svc, "AB-LOCAL-EXISTS-1")
    res = restore_if_empty(svc)
    assert res["restored"] is False and res["reason"] == "base local con episodios"


def test_retention_prunes_old_checkpoints(tmp_path, monkeypatch):
    if not DSN:
        pytest.skip("sin DSN de pruebas")
    from estudiante.persistence.auto_backup import backup_after_teach, prune_checkpoints
    from estudiante.web_service import BrainService

    monkeypatch.setenv("ESTUDIANTE_WEB_ROOT", str(tmp_path / "k"))
    monkeypatch.setenv("ESTUDIANTE_PG_DSN", DSN)
    monkeypatch.setenv("ESTUDIANTE_CKPT_KEEP", "2")
    _reset_checkpoints()
    svc = BrainService(str(tmp_path / "k"))
    for i in range(5):
        _teach(svc, f"AB-KEEP-{i}")
    with psycopg.connect(DSN) as conn:
        n = conn.execute("SELECT count(*) FROM estudante_staging.checkpoints WHERE kind='c3_exact_checkpoint'").fetchone()[0]
    assert n == 2, n
    with psycopg.connect(DSN) as conn:
        assert prune_checkpoints(conn, keep=10) == 0


def test_teach_without_dsn_is_unaffected_when_psycopg_missing(tmp_path, monkeypatch):
    """Regresion: sin DSN, la ensenanza no debe importar psycopg ni fallar 500."""
    import sys
    monkeypatch.setenv("ESTUDIANTE_WEB_ROOT", str(tmp_path / "z"))
    monkeypatch.delenv("ESTUDIANTE_PG_DSN", raising=False)
    monkeypatch.setitem(sys.modules, "psycopg", None)   # simula ausencia del modulo
    from estudiante.web_service import BrainService
    svc = BrainService(str(tmp_path / "z"))
    out = _teach(svc, "AB-NO-PSYCOPG-1")
    assert out["added"] is True and "backup" not in out

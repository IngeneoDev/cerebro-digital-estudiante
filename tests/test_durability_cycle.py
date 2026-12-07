"""Ciclo real de durabilidad: enseñar -> respaldar -> simular reinicio de Render (borrar /var/data) -> restaurar.

Reproduce el fallo del 2026-12-07: tras un despliegue el cerebro volvió a episodio 1 porque
restore_service_c3 exigía que db/c3.sqlite no existiera, y BrainService.get() ya la había creado.
"""
import os
import shutil
import tempfile
import pytest

DSN = os.environ.get("ESTUDIANTE_TEST_PG_DSN", "").strip()
pytestmark = pytest.mark.skipif(not DSN, reason="requiere ESTUDIANTE_TEST_PG_DSN")

os.environ["ESTUDIANTE_PG_DSN"] = DSN

from estudiante.web_service import BrainService
from estudiante.persistence.auto_backup import backup_after_teach, restore_if_empty


def _teach(service, external_id):
    return service.brain_teach(
        backend="C3",
        task_id="T13",
        tool="test.durability",
        op="teach",
        params={"content": {"lesson": f"lección {external_id}"}},
        context_tags=["test"],
        outcome="ok",
        verified=False,
        agent="pytest",
        model="none",
        external_id=external_id,
        evidence={"k": external_id},
    )


def test_teach_backup_restart_restore_cycle():
    root = tempfile.mkdtemp(prefix="estudiante-durabilidad-")
    try:
        # 1) instancia "antes del reinicio"
        a = BrainService(root)
        r1 = _teach(a, "DUR-001")
        assert r1["added"] is True
        r2 = _teach(a, "DUR-002")
        assert r2["added"] is True
        eps_before = [e["id"] for e in a.brain_expertise("C3")["episodes"]]
        assert len(eps_before) >= 2
        a.close()
        for c in list(a._clients.values()):
            c.close()
        a._clients.clear()

        # 2) simular el reinicio de Render: /var/data desaparece
        shutil.rmtree(root)
        os.makedirs(root, exist_ok=True)

        # 3) nueva instancia: primero get() crea la base vacía (esto es lo que rompía la restauración)
        b = BrainService(root)
        b.get("C3")  # base local creada y vacía, igual que en Render
        b._clients.clear()  # cerrar el cliente vacío para que restore lo reemplace

        state = restore_if_empty(b)
        assert state["restored"] is True, state

        # 4) la memoria sobrevivió
        eps_after = [e["id"] for e in b.brain_expertise("C3")["episodes"]]
        assert len(eps_after) >= 2, eps_after
        b.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)

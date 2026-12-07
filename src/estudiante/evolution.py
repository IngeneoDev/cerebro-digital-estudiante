"""Niveles, auto-preguntas y mutaciones arquitectónicas verificables.

Este módulo no afirma biología ni inteligencia consciente. Implementa una
política de ingeniería: el Estudiante propone preguntas y cambios, pero solo
aplica mutaciones cuando existe evidencia de benchmark y una mejora medible.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from estudiante.memory import Episode, Lesson


@dataclass(frozen=True)
class CurriculumTask:
    id: str
    level: int
    task_id: str
    skill: str
    title: str
    instruction: str
    verification: str
    tags: tuple[str, ...]


CURRICULUM: tuple[CurriculumTask, ...] = (
    CurriculumTask(
        "L1-3D-MACRO", 1, "T12", "3d_modeling", "Modelado 3D macroscópico",
        "Construye un avatar CR7 procedural estilizado con anatomía adulta, rostro, cabello, tejido, botas y render de cuerpo completo. No afirmes identidad biométrica.",
        "Blender headless; PNG y BLEND; al menos 120 objetos, 20 materiales y 50.000 triángulos; identity_verified=false.",
        ("blender", "3d_modeling", "macroscopic", "curriculum"),
    ),
    CurriculumTask(
        "L1-RESEARCH", 1, "T13", "research", "Investigación con evidencia",
        "Investiga una pregunta científica con al menos dos fuentes HTTP/S reales. Conserva texto, capturas, hashes y limitaciones.",
        "Dos o más páginas cargadas; evidencia JSON; SHA256; ninguna fuente bloqueada presentada como leída.",
        ("research", "evidence", "curriculum"),
    ),
    CurriculumTask(
        "L1-AI-EFF", 1, "AI_EFFICIENCY", "ai_efficiency", "Benchmark de eficiencia IA",
        "Compara en CPU atención densa tipo transformer con atención lineal, atención dispersa y recurrencia diagonal. Mide calidad, latencia, parámetros y memoria.",
        "Semilla fija; tablas reproducibles; métricas de calidad, latencia, parámetros teóricos de proyección y memoria; no afirmar superioridad universal.",
        ("ai", "efficiency", "benchmark", "curriculum"),
    ),
    CurriculumTask(
        "L1-ARCH", 1, "ARCHITECTURE", "architecture", "Mutación arquitectónica",
        "Propón una mutación del cerebro o de un modelo IA, mide baseline y candidato, y aplícala solo si supera un umbral de no regresión.",
        "Benchmark ejecutado por el servidor; baseline y candidato; benchmark_passed=true; evidencia con hash; criterios de calidad, latencia y memoria.",
        ("architecture", "evolution", "benchmark", "curriculum"),
    ),
    CurriculumTask(
        "L2-ANATOMY", 2, "T12", "3d_modeling", "Anatomía y simetría frente a referencia",
        "Compara el modelo con la foto original y mejora manos con cinco dedos, musculatura, rostro y simetría macroscópica sin destruir la versión anterior ni afirmar identidad biométrica.",
        "PNG, detalle, manos y BLEND; al menos 24 segmentos de dedos, 10 músculos y 20 pares anatómicos con error de simetría menor a 1e-5; identidad no verificada.",
        ("blender", "3d_modeling", "anatomy", "fingers", "muscles", "symmetry", "reference_comparison", "curriculum"),
    ),
    CurriculumTask(
        "L2-NEUROGENESIS", 2, "ARCHITECTURE", "neurogenesis", "Neurogénesis verificada",
        "Añade KC al núcleo C3 y demuestra que mantiene la valencia de validación y no supera el presupuesto de memoria.",
        "Mutación aplicada; delta de valencia acotado; sobrecoste de memoria acotado; reconstrucción reproducible.",
        ("neurogenesis", "c3", "curriculum"),
    ),
    CurriculumTask(
        "L2-PARETO", 2, "AI_EFFICIENCY", "ai_efficiency", "Frontera de Pareto",
        "Busca una configuración que mejore la frontera calidad-latencia-memoria frente al baseline denso sin ocultar pérdidas de calidad.",
        "Resultados por semilla; dominancia de Pareto explicada; artefactos y comandos reproducibles.",
        ("ai", "pareto", "efficiency", "curriculum"),
    ),
    CurriculumTask(
        "L3-TRANSFER", 3, "RESEARCH", "transfer", "Transferencia entre dominios",
        "Transfiere una lección verificada de 3D, investigación o eficiencia a un dominio distinto y compara contra su baseline.",
        "Lección origen y destino; benchmark independiente; evidencia de mejora o resultado nulo honesto.",
        ("transfer", "research", "curriculum"),
    ),
)


def _completed(episodes: Iterable[Episode]) -> set[str]:
    return {
        str(episode.action_signature.params.get("curriculum_id", ""))
        for episode in episodes
        if episode.verified and episode.outcome == "ok" and episode.action_signature.params.get("curriculum_id")
    }


def curriculum_view(episodes: Iterable[Episode]) -> dict[str, Any]:
    ordered = list(episodes)
    completed = _completed(ordered)
    levels: list[dict[str, Any]] = []
    current_level = 1
    max_level = max(task.level for task in CURRICULUM)
    for level in sorted({task.level for task in CURRICULUM}):
        tasks = []
        for task in (item for item in CURRICULUM if item.level == level):
            tasks.append({**asdict(task), "completed": task.id in completed})
        done = sum(task["completed"] for task in tasks)
        levels.append({
            "level": level,
            "title": {1: "Aprendizaje verificado", 2: "Adaptación medida", 3: "Transferencia científica"}[level],
            "completed": done,
            "total": len(tasks),
            "progress": done / len(tasks) if tasks else 0.0,
            "tasks": tasks,
        })
        if level == current_level and done == len(tasks):
            current_level = min(level + 1, max_level)
    return {
        "current_level": current_level,
        "max_level": max_level,
        "completed_ids": sorted(completed),
        "levels": levels,
        "rule": "Se sube de nivel cuando todas las tareas del nivel tienen un episodio verificado y exitoso con su curriculum_id.",
    }


def _question_id(question: str) -> str:
    return "q-" + hashlib.sha256(question.encode("utf-8")).hexdigest()[:16]


def question_candidates(
    episodes: Iterable[Episode],
    lessons: Iterable[Lesson],
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    ordered = list(episodes)
    verified_lessons = [lesson for lesson in lessons if lesson.status == "verificada"]
    questions: list[dict[str, Any]] = []
    for episode in ordered:
        if episode.failed:
            question = f"¿Qué causó {episode.error_class or 'el fallo'} en el episodio #{episode.id} y qué experimento lo refutaría?"
            questions.append({
                "id": _question_id(question), "question": question,
                "reason": f"Fallo real del episodio #{episode.id}: {episode.error_detail[:160]}",
                "priority": "alta", "kind": "failure", "episode_id": episode.id,
            })
    view = curriculum_view(ordered)
    for level in view["levels"]:
        if level["level"] > view["current_level"]:
            continue
        for task in level["tasks"]:
            if not task["completed"]:
                question = f"¿Puedo completar {task['id']} — {task['title']} — con evidencia verificable?"
                questions.append({
                    "id": _question_id(question), "question": question,
                    "reason": f"Tarea pendiente del nivel {level['level']}: {task['verification']}",
                    "priority": "media", "kind": "curriculum", "curriculum_id": task["id"],
                })
    if not any("ai_efficiency" in episode.action_signature.context_tags for episode in ordered):
        question = "¿Qué arquitectura de secuencias mejora la frontera calidad-latencia-memoria frente a la atención densa en CPU?"
        questions.append({
            "id": _question_id(question), "question": question,
            "reason": "No hay episodios verificados de eficiencia IA; el objetivo requiere un benchmark, no una promesa.",
            "priority": "alta", "kind": "research",
        })
    if not verified_lessons:
        question = "¿Qué lección puedo verificar hoy antes de modificar mi arquitectura?"
        questions.append({
            "id": _question_id(question), "question": question,
            "reason": "Sin lecciones verificadas no debe aplicarse una mutación arquitectónica.",
            "priority": "alta", "kind": "verification",
        })
    unique: dict[str, dict[str, Any]] = {}
    for item in questions:
        unique.setdefault(item["id"], item)
    return list(unique.values())[:limit]


def mutation_candidates(core: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    failure_rate = 1.0 - float(metrics.get("success_rate", 0.0))
    return [
        {
            "id": "mut-kc-neurogenesis-32", "kind": "neurogenesis",
            "title": "Añadir 32 KC dispersas", "params": {"new_kc": 32},
            "hypothesis": "Más capacidad de código disperso puede reducir solapamientos sin cambiar la densidad por patrón.",
            "expected_cost": "Aumenta parámetros y estado; debe mantenerse el delta de valencia y la latencia de validación.",
            "priority": "alta" if failure_rate >= 0.25 else "media",
        },
        {
            "id": "mut-kc-sparsity-6", "kind": "sparsity",
            "title": "Reducir código KC de 8 a 6", "params": {"kc_per_pattern": 6},
            "hypothesis": "Un código más disperso puede reducir coste por consulta si preserva la separación de valencia.",
            "expected_cost": "Puede perder capacidad de recuperación; requiere benchmark de no regresión.",
            "priority": "media",
        },
    ]


def validate_mutation_evidence(evidence: dict[str, Any]) -> tuple[bool, list[str]]:
    baseline = evidence.get("baseline", {})
    candidate = evidence.get("candidate", {})
    reasons: list[str] = []
    if not evidence.get("benchmark_passed"):
        reasons.append("benchmark_passed debe ser true")
    if not evidence.get("benchmark_sha256"):
        reasons.append("falta benchmark_sha256")
    try:
        delta = abs(float(candidate.get("mean_abs_valence_delta", 1.0)))
        memory_ratio = float(candidate.get("memory_ratio", 99.0))
        latency_ratio = float(candidate.get("latency_ratio", 99.0))
        quality_delta = float(candidate.get("quality_delta", 1.0))
    except (TypeError, ValueError):
        return False, ["las métricas baseline/candidate no son numéricas"]
    if delta > 0.02:
        reasons.append("delta de valencia > 0.02")
    if memory_ratio > 1.05:
        reasons.append("sobrecoste de memoria > 5%")
    if latency_ratio > 1.25:
        reasons.append("latencia > 125% del baseline")
    if quality_delta < -0.02:
        reasons.append("calidad cae más de 0.02")
    if not baseline:
        reasons.append("falta baseline")
    return not reasons, reasons


def architecture_summary(state: dict[str, Any] | None, mutations: list[dict[str, Any]]) -> dict[str, Any]:
    state = state or {}
    return {
        "version": int(state.get("version", 1)),
        "kc_added": int(state.get("kc_added", 0)),
        "kc_per_pattern": int(state.get("kc_per_pattern", 8)),
        "profile": state.get("profile", {}),
        "applied_mutations": [item for item in mutations if item.get("status") == "applied"],
        "disclaimer": "Mutaciones de ingeniería digital; no son modificaciones biológicas ni equivalencias anatómicas.",
    }

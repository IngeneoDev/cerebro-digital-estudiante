"""Modelo cortical digital hipotético que crece con episodios verificados.

No es una reconstrucción biológica ni afirma homología anatómica entre el
cuerpo fungiforme de Drosophila y la corteza humana.  Su único propósito es
visualizar una hipótesis de ingeniería: reutilizar principios funcionales
(codificación dispersa, asociación y neuromodulación) en un modelo digital.
"""

from __future__ import annotations

from typing import Any, Iterable

from estudiante.memory import Episode


REGION_SPECS = (
    ("sensory_input", "Entrada sensorial", "PN", 256, 4, "analogía funcional"),
    ("sparse_expansion", "Expansión dispersa", "KC", 2000, 24, "analogía funcional"),
    ("association_cortex", "Corteza de asociación", "ASOC", 512, 64, "hipótesis no validada"),
    ("valence_output", "Salida de valencia", "MBON", 16, 2, "analogía funcional"),
    ("neuromodulation", "Modulación", "DAN", 4, 1, "principio general"),
    ("working_memory", "Memoria de trabajo", "WM", 128, 8, "analogía funcional"),
)


def observe(episodes: Iterable[Episode]) -> dict[str, Any]:
    ordered = list(episodes)
    verified = sum(episode.verified for episode in ordered)
    successes = sum(episode.outcome == "ok" for episode in ordered)
    failures = sum(episode.failed for episode in ordered)
    simulated = sum(episode.failed and episode.error_detail.startswith("[SIMULADO]") for episode in ordered)
    total = len(ordered)

    regions = []
    for region_id, label, short, base, growth, status in REGION_SPECS:
        if region_id == "sparse_expansion":
            count = base + growth * verified
        elif region_id == "association_cortex":
            count = base + growth * verified
        elif region_id == "valence_output":
            count = base + growth * failures
        elif region_id == "neuromodulation":
            count = base + growth * simulated
        elif region_id == "working_memory":
            count = base + growth * successes
        else:
            count = base + growth * total
        regions.append(
            {
                "id": region_id,
                "label": label,
                "short": short,
                "neurons": count,
                "status": status,
            }
        )

    total_neurons = sum(region["neurons"] for region in regions)
    total_synapses = 537_020 + 256 * verified + 64 * failures
    return {
        "hypothesis": "cortical_digital_v1",
        "biological_validation": False,
        "anatomical_homology_claimed": False,
        "total_neurons": total_neurons,
        "total_synapses": total_synapses,
        "verified_lessons": verified,
        "growth_events": verified,
        "regions": regions,
        "compatibility": {
            "sparse_coding": "analogía funcional con evidencia en insectos y mamíferos",
            "neuromodulation": "principio general de plasticidad",
            "anatomical_homology": "no establecida; debatida en literatura comparada",
            "biological_implementation": "no realizada",
        },
        "growth_rule": "cada lección verificada añade neuronas virtuales a expansión y asociación; los fallos modulan salida y DAN",
    }

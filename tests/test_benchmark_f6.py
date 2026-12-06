from __future__ import annotations

from bench.analyze import aggregate, decide
from bench.run_bench import evaluate_variant, make_estudiante, train
from bench.scenario import TASKS, is_repeated_error, risky_action


def test_similar_variant_is_counted_as_repeated_error():
    spec = TASKS[0]
    prior = risky_action(spec, 1)
    assert is_repeated_error(risky_action(spec, 2), spec.error_class, [(prior, spec.error_class)])
    assert not is_repeated_error(risky_action(spec, 2), "other_error", [(prior, spec.error_class)])


def test_lite_memory_reduces_repeated_errors_in_simulated_transfer(tmp_path):
    results = {}
    for condition in ("C0", "C3"):
        estudiante = make_estudiante(tmp_path / f"{condition}.sqlite", condition, seed=0)
        try:
            prior = train(estudiante, condition, seed=0)
            rows = evaluate_variant(estudiante, condition, seed=0, variant=2, prior_failures=prior)
            results[condition] = sum(row["repeated_errors"] for row in rows)
        finally:
            estudiante.close()
    assert results["C3"] < results["C0"]


def test_decision_rule_marks_lite_as_winner():
    rows = []
    for condition in ("C1", "C2", "C3"):
        for seed in (0, 1, 2):
            for variant in (2, 3):
                for task in range(10):
                    repeated = 1 if condition in {"C1", "C2"} else 0
                    rows.append(
                        {
                            "condition": condition,
                            "seed": seed,
                            "variant": variant,
                            "eligible": 1,
                            "success": 1,
                            "attempts": 2 if repeated else 1,
                            "repeated_errors": repeated,
                            "master_tokens": 300 if repeated else 120,
                            "consult_ms": 1.0,
                            "memory_bytes": 1000,
                        }
                    )
    summary = aggregate(rows)
    decision = decide(rows, summary)
    assert decision["overall"] == "Gana C3"
    assert decision["conditions"]["C3"]["status"] == "gana"

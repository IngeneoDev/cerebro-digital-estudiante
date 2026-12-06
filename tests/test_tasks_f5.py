from __future__ import annotations

from estudiante.tasks import load_variants, run_suite, run_task


def test_variants_are_three_per_task():
    for index in range(1, 11):
        task_id = f"T{index:02d}"
        assert [row["variant"] for row in load_variants(task_id)] == [1, 2, 3]


def test_gmail_tasks_pass_all_variants_without_real_access(tmp_path):
    for task_id in ("T01", "T02", "T03"):
        for variant in (1, 2, 3):
            result = run_task(task_id, variant=variant, workspace=tmp_path / task_id)
            assert result.passed, result.exception or result.checks


def test_file_and_python_tasks_pass_all_variants(tmp_path):
    for task_id in ("T08", "T09", "T10"):
        for variant in (1, 2, 3):
            result = run_task(task_id, variant=variant, workspace=tmp_path / task_id)
            assert result.passed, result.exception or result.checks


def test_suite_records_expected_count(tmp_path):
    results = run_suite(task_ids=["T01", "T09", "T10"], variants=[1], output_dir=tmp_path / "suite")
    assert len(results) == 3
    assert all(row.passed for row in results)
    assert (tmp_path / "suite" / "runs.json").is_file()
    assert (tmp_path / "suite" / "runs.csv").is_file()

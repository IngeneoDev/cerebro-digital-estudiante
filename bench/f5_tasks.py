from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estudiante.tasks import load_variants, run_suite


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark reproducible de entornos F5")
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    parser.add_argument("--tasks", nargs="*", default=None)
    parser.add_argument("--variants", nargs="*", type=int, default=None)
    args = parser.parse_args()
    results = run_suite(task_ids=args.tasks, variants=args.variants, output_dir=args.output_dir)
    print("task variant result elapsed_ms human_sample")
    for row in results:
        print(f"{row.task_id} {row.variant} {'PASS' if row.passed else 'FAIL'} {row.elapsed_ms:.3f} {row.human_sample_required}")
    counts = Counter(row.task_id for row in results if row.passed)
    print(f"\nPassed: {sum(counts.values())}/{len(results)}")
    print("Passed by task:", dict(counts))


if __name__ == "__main__":
    main()

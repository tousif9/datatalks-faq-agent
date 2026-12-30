"""Compare two prompt versions on the test questions both of them answered.

    uv run python -m eval.compare_prompts v1 v2
"""

import csv
import json
import sys
from pathlib import Path

RESULTS_DIR = Path("eval/results")
METRICS = [
    "good",
    "tool_called",
    "cited_expected_source",
    "answer_relevant",
    "answer_correct",
    "answer_grounded",
    "answer_has_sources",
    "answer_clear",
]


def load(prompt):
    with (RESULTS_DIR / f"agent_results_{prompt}.csv").open(encoding="utf-8") as f:
        return {row["id"]: row for row in csv.DictReader(f)}


def share(rows, metric):
    return round(sum(row[metric] == "True" for row in rows) / len(rows), 3)


def main():
    a, b = sys.argv[1:3] if len(sys.argv) > 2 else ("v1", "v2")
    results_a, results_b = load(a), load(b)
    common = sorted(set(results_a) & set(results_b))

    comparison = {"questions": len(common)}
    for metric in METRICS:
        comparison[metric] = {
            a: share([results_a[i] for i in common], metric),
            b: share([results_b[i] for i in common], metric),
        }

    (RESULTS_DIR / f"compare_{a}_{b}.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print(f"Questions answered by both: {len(common)}")
    print(f"{'metric':24s} {a:>6s} {b:>6s}")
    for metric in METRICS:
        print(f"{metric:24s} {comparison[metric][a]:6.0%} {comparison[metric][b]:6.0%}")


if __name__ == "__main__":
    main()

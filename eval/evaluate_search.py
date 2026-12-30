"""Evaluate search with hit rate and MRR on the test set.

For every test question we know which FAQ record answers it. A search is a
hit if that record is in the top 5 results; MRR also rewards ranking it
first. This needs no LLM, so it is quick to run after any search change.

    uv run python -m eval.evaluate_search
"""

import csv
import json
from pathlib import Path

from faq_agent.ingest import load_documents
from faq_agent.search import FAQSearch

TEST_QUESTIONS = Path("eval/test_questions.csv")
OUTPUT = Path("eval/results/search_metrics.json")


def rank_of(results, record_id):
    """1-based position of the record in the results, or None."""
    for position, result in enumerate(results, 1):
        if result["id"] == record_id:
            return position
    return None


def evaluate(faq_search, test_cases, use_course=False, num_results=5):
    ranks = []
    for case in test_cases:
        course = case["course"] if use_course else None
        results = faq_search.search(case["question"], course=course, num_results=num_results)
        ranks.append(rank_of(results, case["id"]))

    hits = [r is not None for r in ranks]
    return {
        "questions": len(ranks),
        "hit_rate": round(sum(hits) / len(ranks), 3),
        "mrr": round(sum(1 / r for r in ranks if r) / len(ranks), 3),
    }


def main():
    with TEST_QUESTIONS.open(encoding="utf-8") as f:
        test_cases = list(csv.DictReader(f))

    faq_search = FAQSearch(load_documents())

    # The original FAQ questions are an easy baseline; the rewritten ones are
    # closer to what students actually type.
    original = [dict(c, question=c["faq_question"]) for c in test_cases]

    metrics = {
        "original_questions": evaluate(faq_search, original),
        "student_questions": evaluate(faq_search, test_cases),
        "student_questions_with_course_filter": evaluate(faq_search, test_cases, use_course=True),
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    for name, m in metrics.items():
        print(f"{name:40s} hit_rate@5={m['hit_rate']:.3f}  mrr={m['mrr']:.3f}  (n={m['questions']})")


if __name__ == "__main__":
    main()

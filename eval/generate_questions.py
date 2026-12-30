"""Create a test set: one student-style question for each sampled FAQ record.

The original FAQ question is too easy for search (it contains the exact
words of the record), so an LLM rewrites it the way a student would ask in
Slack. Each test question keeps the id of the record that answers it, which
is the ground truth for the search evaluation.

    uv run python -m eval.generate_questions --n 50
"""

import argparse
import csv
import random
import time
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent

from faq_agent.agent import model_name
from faq_agent.ingest import read_faq

from eval.utils import run_with_retry

OUTPUT = Path("eval/test_questions.csv")

INSTRUCTIONS = """
You write test questions for a FAQ search system. You get one FAQ record.
Write one question a student would type in the course Slack when they have
the problem this record solves. Use your own words: don't copy the FAQ
question, and don't mention the answer. Keep it to one or two sentences.
""".strip()


class TestQuestion(BaseModel):
    question: str


def sample_records(records, n, seed=42):
    """Sample records with an answer long enough to be a real test case."""
    candidates = [r for r in records if len(r["content"]) >= 100]
    random.Random(seed).shuffle(candidates)
    return candidates[:n]


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument("--delay", type=float, default=4.0, help="seconds between calls")
    args = parser.parse_args()

    generator = Agent(model_name(), name="question_generator", instructions=INSTRUCTIONS, output_type=TestQuestion)
    records = sample_records(read_faq(), args.n)

    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "course", "faq_question", "question"])
        writer.writeheader()
        for i, record in enumerate(records, 1):
            prompt = f"Course: {record['course']}\nQuestion: {record['question']}\nAnswer: {record['content']}"
            result = run_with_retry(generator, prompt)
            writer.writerow(
                {
                    "id": record["id"],
                    "course": record["course"],
                    "faq_question": record["question"],
                    "question": result.output.question,
                }
            )
            print(f"[{i}/{len(records)}] {result.output.question}")
            time.sleep(args.delay)

    print(f"Saved {len(records)} questions to {OUTPUT}")


if __name__ == "__main__":
    main()

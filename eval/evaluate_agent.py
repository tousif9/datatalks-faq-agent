"""Run the agent on the test questions and grade the answers.

Two kinds of checks:
- Code checks from the run itself: did the agent call the search tool, and
  did it cite the FAQ record that answers the question?
- An LLM judge that grades each answer against a checklist and gives an
  overall good/bad verdict with its reasoning.

Every run is also saved to logs/ with source="eval". Use --prompt to compare
system prompt versions on the same test set. With --reuse-logs, questions
that already have a recorded eval run for this prompt are judged from the log
instead of calling the agent again (useful on a free-tier API quota).

    uv run python -m eval.evaluate_agent --prompt v2 --n 50
"""

import argparse
import csv
import json
import time
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_ai import Agent

from faq_agent import build
from faq_agent.agent import PROMPTS, model_name
from faq_agent.logs import LOG_DIR, extract_tool_calls, load_log, log_run
from faq_agent.search import source_url

from eval.utils import run_with_retry

TEST_QUESTIONS = Path("eval/test_questions.csv")
RESULTS_DIR = Path("eval/results")

JUDGE_INSTRUCTIONS = """
You are an expert evaluator of an AI assistant that answers students'
questions about the DataTalksClub courses using the course FAQ.

You get the assistant's instructions (<INSTRUCTIONS>), the student question
(<QUESTION>), the FAQ answer that is known to answer it (<REFERENCE>) and the
assistant's answer (<ANSWER>).

Check every item of the checklist, then give an overall verdict.
Mark the answer 'bad' if it misses the point of the question, contradicts
the reference or has no source links.
""".strip()

JUDGE_PROMPT = """
<INSTRUCTIONS>{instructions}</INSTRUCTIONS>
<QUESTION>{question}</QUESTION>
<REFERENCE>{reference}</REFERENCE>
<ANSWER>{answer}</ANSWER>
""".strip()

CHECKS = ["answer_relevant", "answer_correct", "answer_grounded", "answer_has_sources", "answer_clear"]


class AnswerEvaluation(BaseModel):
    reasoning: str = Field(description="Reasoning about the quality of the answer.")
    answer_relevant: bool = Field(description="The answer addresses the student's question.")
    answer_correct: bool = Field(description="The answer agrees with the reference FAQ answer.")
    answer_grounded: bool = Field(description="No important facts that are not in the FAQ.")
    answer_has_sources: bool = Field(description="The answer links to the FAQ records it used.")
    answer_clear: bool = Field(description="The answer is short, practical and easy to follow.")
    score: Literal["good", "bad"] = Field(description="Overall verdict.")


def recorded_runs(agent_name):
    """Latest recorded eval run per test case for this agent version."""
    runs = {}
    for path in sorted(LOG_DIR.glob(f"{agent_name}_*.json")):
        log = load_log(path)
        if log.get("source") == "eval" and log.get("test_case_id"):
            runs[log["test_case_id"]] = log
    return runs


def answer_question(agent, case, reuse):
    """Return (answer, tool_calls), from a recorded run or a new one."""
    if case["id"] in reuse:
        log = reuse[case["id"]]
        return log["answer"], log["tool_calls"]
    result = run_with_retry(agent, case["question"])
    log_run(agent, result, source="eval", extra={"test_case_id": case["id"]})
    return result.output, extract_tool_calls(result.new_messages())


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", choices=sorted(PROMPTS), default="v2")
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument("--delay", type=float, default=6.0, help="seconds between questions")
    parser.add_argument("--reuse-logs", action="store_true", help="judge recorded runs instead of rerunning them")
    parser.add_argument("--judge-model", default=None, help="model for the judge (default: the agent's model)")
    args = parser.parse_args()

    with TEST_QUESTIONS.open(encoding="utf-8") as f:
        test_cases = list(csv.DictReader(f))[: args.n]

    agent, faq_search, courses = build(prompt=args.prompt)
    instructions = PROMPTS[args.prompt].format(courses=", ".join(courses))
    records = {d["id"]: d for d in faq_search.index.docs}
    judge_model = args.judge_model or model_name()
    judge = Agent(judge_model, name="judge", instructions=JUDGE_INSTRUCTIONS, output_type=AnswerEvaluation)

    reuse = recorded_runs(agent.name) if args.reuse_logs else {}

    rows = []
    for i, case in enumerate(test_cases, 1):
        record = records[case["id"]]
        try:
            answer, calls = answer_question(agent, case, reuse)
            evaluation = run_with_retry(
                judge,
                JUDGE_PROMPT.format(
                    instructions=instructions,
                    question=case["question"],
                    reference=record["content"],
                    answer=answer,
                ),
            ).output
        except Exception as error:  # noqa: BLE001 - keep going, report it
            print(f"[{i}/{len(test_cases)}] skipped: {type(error).__name__}: {error}")
            continue

        row = {
            "id": case["id"],
            "question": case["question"],
            "tool_called": len(calls) > 0,
            "num_searches": len(calls),
            "cited_expected_source": source_url(record["filename"]) in answer,
            **{name: getattr(evaluation, name) for name in CHECKS},
            "good": evaluation.score == "good",
            "reasoning": evaluation.reasoning,
            "answer": answer,
        }
        rows.append(row)
        print(f"[{i}/{len(test_cases)}] {evaluation.score:4s} searches={len(calls)} "
              f"cited={row['cited_expected_source']} | {case['question'][:70]}")
        time.sleep(args.delay)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with (RESULTS_DIR / f"agent_results_{args.prompt}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    metrics = ["good", "tool_called", "cited_expected_source", *CHECKS]
    summary = {m: round(sum(r[m] for r in rows) / len(rows), 3) for m in metrics}
    summary["avg_searches"] = round(sum(r["num_searches"] for r in rows) / len(rows), 2)
    summary["questions"] = len(rows)
    summary["prompt"] = args.prompt
    summary["model"] = model_name()
    summary["judge_model"] = judge_model
    (RESULTS_DIR / f"agent_metrics_{args.prompt}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\nPrompt {args.prompt}: share of answers that pass each check")
    for m in metrics:
        print(f"  {m:24s} {summary[m]:.0%}")


if __name__ == "__main__":
    main()

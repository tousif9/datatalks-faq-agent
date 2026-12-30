# DataTalksClub FAQ Assistant

A conversational AI agent that answers questions about the free
[DataTalksClub](https://datatalks.club/) courses (the Zoomcamps), using the
community FAQ as its knowledge base. Every answer links to the FAQ records it
is based on.

Built as my project for the
[AI Hero: 7-Day AI Agents Crash-Course](https://aishippinglabs.com/courses/aihero).

![The FAQ assistant answering a Docker question with a link to its source](images/app-answer.png)

## The problem

Thousands of students take the Zoomcamps every year, and many of them run
into the same problems: Docker permissions, BigQuery credentials, Kafka
connections, homework deadlines, certificates. The answers already exist in
the [DataTalksClub/faq](https://github.com/DataTalksClub/faq) repository
(1,500+ records), but finding the right one means scrolling through long
pages or knowing the exact words.

This agent lets a student ask in their own words, searches the FAQ for them,
and replies with a short answer and links to the sources.

## How it works

```mermaid
flowchart LR
    A[DataTalksClub/faq<br>GitHub repo] -->|gitsource| B[Ingest<br>parse frontmatter,<br>add course/section]
    B --> C[Prepare<br>keep short records whole,<br>chunk long ones]
    C --> D[minsearch index<br>text + course filter]
    U[Student question] --> E[Pydantic AI agent<br>Gemini]
    E -->|search_faq tool| D
    D -->|top 5 records| E
    E --> F[Answer + source links]
    E --> L[logs/*.json]
```

1. **Ingestion** ([`faq_agent/ingest.py`](faq_agent/ingest.py)):
   downloads the FAQ repository with `gitsource`, parses the YAML frontmatter
   of every Markdown file and keeps only real FAQ records (files under
   `_questions/`). The course and section are taken from the file path.
2. **Chunking**: see [Chunking decisions](#chunking-decisions) below.
3. **Search** ([`faq_agent/search.py`](faq_agent/search.py)): a `minsearch`
   text index over the question, answer and section, with a keyword filter
   on the course. Words in the question are boosted, because students
   usually describe the same problem as the FAQ title. Following the course,
I kept lexical search: it is fast, easy to debug, and handles error messages
and command names well. The search evaluation below shows where it misses.
4. **Agent** ([`faq_agent/agent.py`](faq_agent/agent.py)): a Pydantic AI
   agent with one tool, `search_faq(query, course)`. The instructions make it
   search before answering, answer only from the results, and end with a
   list of sources. There are two prompt versions: `v1` (short, close to the
   course's first prompt) and `v2` (the default, with rules written after
   reading the v1 answers). The evaluation compares them.
5. **Logging** ([`faq_agent/logs.py`](faq_agent/logs.py)): every run (CLI,
   Streamlit or evaluation) is saved to `logs/` as JSON with the full message
   history, including the tool calls.
6. **Interfaces**: a Streamlit chat app ([`app.py`](app.py)) and a terminal
   chat ([`main.py`](main.py)).

## Dataset

| | |
|---|---|
| Source | [DataTalksClub/faq](https://github.com/DataTalksClub/faq) |
| FAQ records | 1,525 Markdown files with YAML frontmatter |
| Courses | 7 (Data Engineering, ML, MLOps, LLM, AI Dev Tools, Stock Markets Analytics, Production AI Agents) |
| Fields | `id`, `question`, `sort_order`, answer (`content`), `filename` + `course`, `section` added from the path |
| Answer length | median 470 characters, max 4,301 |

The repository also contains files that are not FAQ records (`README.md`,
`AGENTS.md`, agent skills, logs). They are filtered out during ingestion.

## Chunking decisions

On Day 1 I compared the sliding-window settings from the course on all
1,536 Markdown files of the repo:

| size / step | Chunks |
|---|---|
| 1000 / 500 | 2,004 |
| 2000 / 1000 | 1,622 |

Inspecting the chunks showed that chunking every record makes things worse
for this dataset:

- A FAQ record is already one self-contained answer, and most of them
  (median 470 characters) are shorter than any window.
- With 1000/500, long answers are cut in the middle of commands and code
  blocks, and the second half of an answer loses its question.

So the pipeline **keeps records up to 2,000 characters whole** and splits
only the 27 longer records with a 2000/1000 window (50% overlap, so a step
is never cut without context on one side). This gives **1,563 pieces** in the
index. Each piece keeps the record's `question`, `id` and `course`, so a
chunk of a long answer can still be matched by its question.

## Evaluation

All evaluation code is in [`eval/`](eval/) and the results are in
[`eval/results/`](eval/results/).

**1. Test set** ([`eval/generate_questions.py`](eval/generate_questions.py)).
Searching with the original FAQ questions is too easy (they contain the exact
words of the record), so an LLM rewrites a sample of records as questions a
student would type in Slack. Each test question keeps the `id` of the record
that answers it: [`eval/test_questions.csv`](eval/test_questions.csv).

**2. Search metrics** ([`eval/evaluate_search.py`](eval/evaluate_search.py)).
Hit rate@5 (is the right record in the top 5?) and MRR, without any LLM.

| Queries (50 test cases) | Hit rate@5 | MRR |
|---|---|---|
| Original FAQ questions (easy baseline) | 1.00 | 1.00 |
| Student-style questions | 0.86 | 0.76 |
| Student-style questions + course filter | **0.92** | **0.84** |

Text search finds the right record in the top 5 for 86% of the rewritten
questions, and passing the course as a filter brings this to 92%. That is
why the agent's tool takes an optional `course` argument. Results:
[`eval/results/search_metrics.json`](eval/results/search_metrics.json).

**3. Agent evaluation** ([`eval/evaluate_agent.py`](eval/evaluate_agent.py)).
The agent answers every test question. Code checks read the run itself (did
it call the tool, did it cite the right record), and an LLM judge grades each
answer against a checklist (relevant, correct compared to the reference
answer, grounded, has sources, clear).

Both prompt versions were run on the same test questions with
`google:gemini-3.5-flash-lite` as the agent, and judged by
`google:gemini-3.1-flash-lite`. The table uses the 48 questions both versions
answered (two v2 runs were lost when the free daily quota ran out).

| Check (share of answers that pass) | v1 prompt | v2 prompt |
|---|---|---|
| Judge verdict: good | **96%** | 92% |
| Agent called the search tool | 100% | 100% |
| Cited the exact FAQ record that answers the question | 77% | **92%** |
| Relevant to the question | 100% | 100% |
| Correct compared to the reference answer | 98% | 94% |
| Grounded in the FAQ | 98% | 94% |
| Has source links | 96% | 98% |
| Clear and practical | 100% | 100% |

What this shows:

- Both versions always search before answering and almost always link their
  sources, so the answers are grounded.
- **v2 cites the right FAQ record much more often (77% → 92%)**. Its prompt
  asks it to pass the course to the search tool and to cite every record it
  used as a `[question](source)` link, which makes the citations more precise.
- v2 has two more "bad" verdicts. Reading the judge's reasoning, these are
  questions where search didn't return the right record and v2, as
  instructed, said the FAQ doesn't cover it instead of giving general advice.
  Improving search (see Limitations) is the fix, not a looser prompt.
- I kept v2 as the default because a correct citation is what lets a student
  check the answer.

Full results with the judge's reasoning for every answer:
[`eval/results/agent_results_v1.csv`](eval/results/agent_results_v1.csv),
[`eval/results/agent_results_v2.csv`](eval/results/agent_results_v2.csv),
[`eval/results/compare_v1_v2.json`](eval/results/compare_v1_v2.json).

## Setup

You need Python 3.12+, [uv](https://docs.astral.sh/uv/) and a free
[Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/tousif9/datatalks-faq-agent.git
cd datatalks-faq-agent
uv sync
```

Create a `.env` file with your key (see [`.env.example`](.env.example)):

```bash
cp .env.example .env
# then edit .env:
# GOOGLE_API_KEY=your-key-here
```

The default model is `google:gemini-3.5-flash-lite`. To use another one, set
`FAQ_AGENT_MODEL` in `.env`.

## Usage

Streamlit app:

```bash
uv run streamlit run app.py
```

Then open http://localhost:8501, pick a course (optional) and ask a question.

![Start screen of the Streamlit app](images/app-home.png)

Terminal chat:

```bash
uv run python main.py
```

A real answer from the agent (it searched twice, then answered):

```text
You: I get permission denied when I run docker commands without sudo. How do I fix it?

Agent: To fix the "permission denied" error when running Docker commands
without `sudo`, you need to add your user to the `docker` group:

    sudo usermod -aG docker $USER

After running the command, log out and log back in (or restart your
terminal / session) for the changes to take effect.

Sources:
- [Install docker in WSL2 without installing Docker Desktop](https://github.com/DataTalksClub/faq/blob/main/_questions/mlops-zoomcamp/module-1/046_1bc7beaf5d_install-docker-in-wsl2-without-installing-docker-d.md)
```

Check the ingestion and run the tests:

```bash
uv run python -m faq_agent.ingest   # dataset statistics
uv run pytest                       # ingestion and search tests (no API key needed)
```

Run the evaluation:

```bash
uv run python -m eval.generate_questions --n 50   # build the test set
uv run python -m eval.evaluate_search             # hit rate and MRR
uv run python -m eval.evaluate_agent --prompt v1 --reuse-logs   # agent + LLM judge
uv run python -m eval.evaluate_agent --prompt v2 --reuse-logs
uv run python -m eval.compare_prompts v1 v2       # side-by-side table
```

The free Gemini tier allows a limited number of requests per day per model.
`--reuse-logs` judges answers that were already recorded in `logs/` instead of
asking the agent again, and `--judge-model` lets the judge use a different
model (and quota) than the agent.

## Deployment (Streamlit Community Cloud)

1. Push the repository to GitHub.
2. On [share.streamlit.io](https://share.streamlit.io/), create an app from
   the repo with `app.py` as the main file. `requirements.txt` is generated
   with `uv export --no-hashes --no-dev -o requirements.txt`.
3. In the app's **Settings → Secrets**, add your own key:

   ```toml
   GOOGLE_API_KEY = "your-key"
   ```

## Project structure

```text
├── app.py                    # Streamlit chat UI
├── main.py                   # terminal chat
├── faq_agent/
│   ├── ingest.py             # download, parse, filter and chunk the FAQ
│   ├── search.py             # minsearch index and result formatting
│   ├── agent.py              # Pydantic AI agent with the search_faq tool
│   └── logs.py               # save every run as JSON
├── eval/
│   ├── generate_questions.py # LLM-generated test set
│   ├── evaluate_search.py    # hit rate and MRR
│   ├── evaluate_agent.py     # code checks + LLM judge
│   ├── compare_prompts.py    # compare two prompt versions
│   ├── utils.py              # retry helper for rate limits
│   ├── test_questions.csv
│   └── results/
├── tests/test_pipeline.py    # unit tests for ingestion and search
├── images/                   # screenshots for this README
├── pyproject.toml / uv.lock  # dependencies (uv)
├── requirements.txt          # for Streamlit Community Cloud
└── .env.example
```

## Limitations and next steps

- Search is lexical only. Questions that use very different words from the
  FAQ can miss the right record; adding vector search (hybrid) is the next
  step.
- The index is built at startup from GitHub, so the first start takes a few
  seconds and needs internet access.
- The agent only knows what is in the FAQ. It doesn't read course videos,
  homework pages or Slack.
- The LLM judge is a Gemini model like the agent, so its grades are a guide,
  not ground truth.
- On the free Gemini tier the agent stops answering once the daily request
  limit for the model is used up. Set `FAQ_AGENT_MODEL` to another Gemini
  model to keep going.

## Acknowledgements

- [AI Hero](https://aishippinglabs.com/courses/aihero) by Alexey Grigorev
- The [DataTalksClub](https://datatalks.club/) community, who wrote the FAQ

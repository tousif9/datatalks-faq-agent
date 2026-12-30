"""Download, parse and prepare the DataTalksClub FAQ repository.

The FAQ repository (https://github.com/DataTalksClub/faq) stores one question
per Markdown file under ``_questions/<course>/<section>/``. Each file has YAML
frontmatter (``id``, ``question``, ``sort_order``, ...) and the answer as the
Markdown body.

A typical record is short (median ~470 characters) and already answers one
question, so records are kept whole. The few long records (over
``CHUNK_SIZE`` characters) are split with a sliding window so that no piece
is longer than the window. See README.md for how these values were chosen.
"""

from gitsource import GithubRepositoryDataReader, chunk_documents

REPO_OWNER = "DataTalksClub"
REPO_NAME = "faq"
CHUNK_SIZE = 2000
CHUNK_STEP = 1000


def read_faq(repo_owner=REPO_OWNER, repo_name=REPO_NAME):
    """Download the FAQ repo and parse every FAQ record into a dict."""
    reader = GithubRepositoryDataReader(
        repo_owner=repo_owner,
        repo_name=repo_name,
        allowed_extensions={"md"},
    )
    docs = [f.parse() for f in reader.read()]
    return [add_metadata(d) for d in docs if is_faq_record(d)]


def is_faq_record(doc):
    """Keep real FAQ records and skip README, AGENTS.md, skills and logs."""
    return doc["filename"].startswith("_questions/") and "question" in doc


def add_metadata(doc):
    """Add the course and section, taken from the file path."""
    parts = doc["filename"].split("/")
    doc["course"] = parts[1]
    doc["section"] = parts[2] if len(parts) > 3 else ""
    return doc


def prepare(docs, size=CHUNK_SIZE, step=CHUNK_STEP):
    """Keep short records whole and split long ones with a sliding window."""
    short = [dict(d, start=0) for d in docs if len(d["content"]) <= size]
    long = [d for d in docs if len(d["content"]) > size]
    return short + chunk_documents(long, size=size, step=step)


def load_documents():
    """Download the FAQ and return the pieces that go into the search index."""
    return prepare(read_faq())


if __name__ == "__main__":
    docs = read_faq()
    print(f"FAQ records: {len(docs)}")

    courses = sorted({d["course"] for d in docs})
    print(f"Courses ({len(courses)}): {courses}")

    lengths = sorted(len(d["content"]) for d in docs)
    print(
        "Answer length min/median/max:",
        lengths[0],
        lengths[len(lengths) // 2],
        lengths[-1],
    )

    pieces = prepare(docs)
    print(f"Pieces in the index (size={CHUNK_SIZE}, step={CHUNK_STEP}): {len(pieces)}")

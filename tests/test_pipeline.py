"""Tests for ingestion and search. They use small made-up records, no network."""

from faq_agent.ingest import add_metadata, is_faq_record, prepare
from faq_agent.search import FAQSearch, source_url

RECORDS = [
    {
        "id": "a1",
        "question": "Docker: permission denied when running docker commands",
        "content": "Add your user to the docker group with sudo usermod -aG docker $USER.",
        "filename": "_questions/data-engineering-zoomcamp/module-1/001_a1_docker.md",
    },
    {
        "id": "b2",
        "question": "How do I install MLflow?",
        "content": "Run pip install mlflow, then start the UI with mlflow ui.",
        "filename": "_questions/mlops-zoomcamp/module-2/002_b2_mlflow.md",
    },
    {
        "id": "c3",
        "question": "A very long answer",
        "content": "word " * 1000,  # 5000 characters
        "filename": "_questions/llm-zoomcamp/general/003_c3_long.md",
    },
]


def documents():
    return prepare([add_metadata(dict(r)) for r in RECORDS])


def test_only_faq_records_are_kept():
    assert is_faq_record(RECORDS[0])
    assert not is_faq_record({"filename": "README.md", "content": "..."})


def test_metadata_comes_from_the_path():
    doc = add_metadata(dict(RECORDS[0]))
    assert doc["course"] == "data-engineering-zoomcamp"
    assert doc["section"] == "module-1"


def test_short_records_stay_whole_and_long_ones_are_chunked():
    docs = documents()
    assert sum(d["id"] == "a1" for d in docs) == 1
    long_pieces = [d for d in docs if d["id"] == "c3"]
    assert len(long_pieces) > 1
    assert all(len(d["content"]) <= 2000 for d in docs)


def test_search_finds_the_right_record():
    results = FAQSearch(documents()).search("docker permission denied")
    assert results[0]["id"] == "a1"
    assert results[0]["source"] == source_url(RECORDS[0]["filename"])


def test_course_filter():
    results = FAQSearch(documents()).search("install", course="mlops-zoomcamp")
    assert {r["course"] for r in results} == {"mlops-zoomcamp"}

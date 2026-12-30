"""Text search over the FAQ pieces with minsearch."""

from minsearch import Index

GITHUB_BASE_URL = "https://github.com/DataTalksClub/faq/blob/main"

TEXT_FIELDS = ["question", "content", "section"]
KEYWORD_FIELDS = ["course", "id"]

# A word in the question counts more than the same word in the answer
BOOST = {"question": 3.0, "section": 0.5, "content": 1.0}


class FAQSearch:
    """Wraps a minsearch index and returns results ready for the agent."""

    def __init__(self, documents):
        self.index = Index(text_fields=TEXT_FIELDS, keyword_fields=KEYWORD_FIELDS)
        self.index.fit(documents)

    def search(self, query, course=None, num_results=5):
        filter_dict = {"course": course} if course else {}
        results = self.index.search(
            query,
            filter_dict=filter_dict,
            boost_dict=BOOST,
            num_results=num_results,
        )
        return [format_result(r) for r in results]


def source_url(filename):
    """Link to the FAQ record on GitHub, used for citations."""
    return f"{GITHUB_BASE_URL}/{filename}"


def format_result(result):
    return {
        "id": result.get("id"),
        "course": result["course"],
        "question": result["question"],
        "answer": result["content"],
        "source": source_url(result["filename"]),
    }

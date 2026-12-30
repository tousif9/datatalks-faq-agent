"""A conversational agent that answers questions from the DataTalksClub FAQ."""

from faq_agent.agent import create_agent
from faq_agent.ingest import load_documents
from faq_agent.search import FAQSearch


def build(model=None, prompt="v2"):
    """Download the FAQ, build the index and return (agent, search, courses)."""
    documents = load_documents()
    courses = sorted({d["course"] for d in documents})
    faq_search = FAQSearch(documents)
    agent = create_agent(faq_search, courses, model=model, prompt=prompt)
    return agent, faq_search, courses

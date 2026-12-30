"""The FAQ agent: a Gemini model with a search tool over the FAQ index."""

import os

from pydantic_ai import Agent

DEFAULT_MODEL = "google:gemini-3.5-flash-lite"

# v1: a short prompt, close to the first version from the course
INSTRUCTIONS_V1 = """
You are a helpful assistant for the DataTalksClub courses ({courses}).
Use the search tool to find relevant information in the course FAQ before
answering. Include links to the sources you used.
""".strip()

# v2: the current prompt, written after reading the v1 answers
INSTRUCTIONS_V2 = """
You are a teaching assistant for the free DataTalksClub courses
({courses}). You answer students' questions using the course FAQ.

Rules:
- Always call the `search_faq` tool before you answer. If the question
  mentions a course, pass it as `course`. Search again with other words
  if the first results don't answer the question.
- Answer only with facts from the search results. If the FAQ doesn't
  cover the question, say so and suggest asking in the course Slack.
- Keep the answer short and practical: steps, commands or settings first.
- End with a "Sources" list with the `source` link of every FAQ record you
  used, written as [question](source).
""".strip()

PROMPTS = {"v1": INSTRUCTIONS_V1, "v2": INSTRUCTIONS_V2}
DEFAULT_PROMPT = "v2"


def model_name():
    """The model can be changed with the FAQ_AGENT_MODEL variable."""
    return os.getenv("FAQ_AGENT_MODEL", DEFAULT_MODEL)


def create_agent(faq_search, courses, model=None, prompt=DEFAULT_PROMPT):
    """Create the agent with a `search_faq` tool bound to `faq_search`."""
    agent = Agent(
        model or model_name(),
        name=f"faq_agent_{prompt}",
        instructions=PROMPTS[prompt].format(courses=", ".join(courses)),
    )

    @agent.tool_plain
    def search_faq(query: str, course: str | None = None) -> list[dict]:
        """Search the DataTalksClub FAQ.

        Args:
            query: The search query, in plain words.
            course: Optional course to search in, one of the course slugs
                such as "data-engineering-zoomcamp".

        Returns:
            Up to 5 FAQ records with the question, answer and source link.
        """
        if course not in courses:
            course = None
        return faq_search.search(query, course=course)

    return agent

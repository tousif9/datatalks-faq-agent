"""Chat with the FAQ agent in the terminal.

    uv run python main.py
"""

from dotenv import load_dotenv

from faq_agent import build
from faq_agent.logs import log_run


def main():
    load_dotenv()
    print("Downloading the FAQ and building the index...")
    agent, _, courses = build()
    print(f"Ready. Courses: {', '.join(courses)}")
    print("Ask a question, or type 'exit' to quit.\n")

    history = []
    while True:
        question = input("You: ").strip()
        if question.lower() in {"exit", "quit", "q"}:
            break
        if not question:
            continue

        result = agent.run_sync(question, message_history=history)
        history = result.all_messages()
        log_run(agent, result, source="cli")
        print(f"\nAgent: {result.output}\n")


if __name__ == "__main__":
    main()

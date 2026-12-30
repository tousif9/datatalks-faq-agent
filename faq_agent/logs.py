"""Save every agent run as a JSON file, so runs can be reviewed and evaluated."""

import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from pydantic_ai.messages import ModelMessagesTypeAdapter, ToolCallPart

LOG_DIR = Path(os.getenv("LOGS_DIRECTORY", "logs"))


def extract_tool_calls(messages):
    """The search calls the agent made: tool name and arguments."""
    calls = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, ToolCallPart):
                arguments = part.args
                if isinstance(arguments, str):
                    arguments = json.loads(arguments or "{}")
                calls.append({"name": part.tool_name, "arguments": arguments})
    return calls


def log_run(agent, result, source="user", extra=None):
    """Write the prompt, answer and full message history of one run."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    messages = ModelMessagesTypeAdapter.dump_python(result.all_messages(), mode="json")
    now = datetime.now(timezone.utc)

    entry = {
        "agent_name": agent.name,
        "model": str(agent.model.model_name) if agent.model else None,
        "source": source,
        "timestamp": now.isoformat(),
        "question": first_user_prompt({"messages": messages}),
        "answer": result.output,
        "tool_calls": extract_tool_calls(result.new_messages()),
        "messages": messages,
        **(extra or {}),
    }

    name = f"{agent.name}_{now:%Y%m%d_%H%M%S}_{secrets.token_hex(3)}.json"
    path = LOG_DIR / name
    path.write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_log(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def first_user_prompt(log):
    for message in log["messages"]:
        for part in message.get("parts", []):
            if part.get("part_kind") == "user-prompt":
                return part["content"]
    return None

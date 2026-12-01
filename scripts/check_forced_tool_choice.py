"""
Minimal proof for docs/DECISIONS.md D1: does the tutor model accept a forced tool call?

Sends the same tiny request with tool_choice = auto / any / tool to each model,
using the token-counting endpoint (free, and per the docs it applies the same
tool_choice validation as the Messages API). Prints ACCEPTED or REJECTED (400).

Run from the repo root (needs ANTHROPIC_API_KEY in .env or the environment):
    backend/.venv/bin/python scripts/check_forced_tool_choice.py
"""

import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MODELS = [
    os.environ.get("TUTOR_MODEL", "claude-sonnet-5-5"),
    os.environ.get("ASSESSOR_MODEL", "claude-haiku-5-5"),
]

TOOL = {
    "name": "record_assessment",
    "description": "Record the student's understanding level.",
    "input_schema": {
        "type": "object",
        "properties": {"level": {"type": "string", "enum": ["not_yet", "partly", "secure"]}},
        "required": ["level"],
        "additionalProperties": False,
    },
}

CHOICES = {
    "auto": {"type": "auto"},
    "any": {"type": "any"},
    "tool": {"type": "tool", "name": "record_assessment"},
}


def main() -> None:
    client = anthropic.Anthropic()
    for model in MODELS:
        for label, choice in CHOICES.items():
            try:
                client.messages.count_tokens(
                    model=model,
                    tools=[TOOL],
                    tool_choice=choice,
                    messages=[{"role": "user", "content": "Cells are the basic unit of life."}],
                )
                print(f"{model:24} tool_choice={label:5} ACCEPTED")
            except anthropic.BadRequestError as err:
                print(f"{model:24} tool_choice={label:5} REJECTED (400): {err.message}")


if __name__ == "__main__":
    main()

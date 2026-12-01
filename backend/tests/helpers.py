"""Shared test helpers: async HTTP calls, SSE parsing and a fake LLM."""

import json

from asgiref.sync import async_to_sync
from django.test import AsyncClient

from tutor import llm


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        if not block:
            continue
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def _request(method: str, url: str, payload: dict | None = None):
    client = AsyncClient()
    if method == "GET":
        response = await client.get(url)
    else:
        response = await client.post(url, data=json.dumps(payload or {}), content_type="application/json")
    if response.streaming:
        body = b"".join([chunk async for chunk in response.streaming_content]).decode()
    else:
        body = response.content.decode()
    return response, body


request = async_to_sync(_request)


def post(url: str, payload: dict | None = None):
    return request("POST", url, payload)


def get(url: str):
    return request("GET", url)


class FakeLLM:
    """Replaces llm.stream_reply. Records what it was called with."""

    def __init__(self, *items, error: llm.LLMError | None = None):
        self.items = items
        self.error = error
        self.calls: list[tuple[str, list[dict]]] = []

    async def __call__(self, system, messages):
        self.calls.append((system, messages))
        for item in self.items:
            yield item
        if self.error:
            raise self.error


def reply(*texts: str) -> FakeLLM:
    """A fake LLM that streams `texts` and finishes normally."""
    return FakeLLM(*(llm.TextDelta(t) for t in texts), llm.ReplyFinished("end_turn", 10, 5))


class FakeAssessor:
    """Replaces llm.assess. Returns the queued verdicts in order (an LLMError is raised instead)."""

    def __init__(self, *verdicts):
        self.verdicts = list(verdicts)
        self.calls: list[str] = []

    async def __call__(self, system, prompt, schema):
        self.calls.append(prompt)
        verdict = self.verdicts.pop(0)
        if isinstance(verdict, Exception):
            raise verdict
        return schema(**verdict)


def verdict(level="partly", evidence="", attempt="none", misconceptions=()):
    return {"level": level, "evidence": evidence, "attempt": attempt, "misconceptions_shown": list(misconceptions)}

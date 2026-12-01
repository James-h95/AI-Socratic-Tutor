"""M1 spike: SSE streaming endpoint, with the LLM replaced by fakes."""

import json

import pytest
from asgiref.sync import async_to_sync
from django.test import AsyncClient

from tutor import llm

URL = "/api/spike/stream"


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def _post(payload: dict):
    response = await AsyncClient().post(URL, data=json.dumps(payload), content_type="application/json")
    if response.streaming:
        body = b"".join([chunk async for chunk in response.streaming_content]).decode()
    else:
        body = response.content.decode()
    return response, body


post = async_to_sync(_post)


def fake_stream(*items, error: llm.LLMError | None = None):
    async def _stream(system, messages):
        for item in items:
            yield item
        if error:
            raise error

    return _stream


def test_streams_tokens_then_done(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", fake_stream(
        llm.TextDelta("What do "),
        llm.TextDelta("you think?"),
        llm.ReplyFinished(stop_reason="end_turn", input_tokens=10, output_tokens=5),
    ))

    response, body = post({"message": "What is a cell?"})

    assert response.status_code == 200
    assert response["Content-Type"] == "text/event-stream"
    assert response["Cache-Control"] == "no-cache"
    assert response["X-Accel-Buffering"] == "no"
    events = parse_sse(body)
    assert [name for name, _ in events] == ["token", "token", "done"]
    assert "".join(data["text"] for name, data in events if name == "token") == "What do you think?"
    assert events[-1][1]["stop_reason"] == "end_turn"


def test_error_mid_stream_sends_error_event(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", fake_stream(
        llm.TextDelta("Partial "),
        error=llm.LLMError("unavailable", retryable=True),
    ))

    _, body = post({"message": "What is a cell?"})

    events = parse_sse(body)
    assert [name for name, _ in events] == ["token", "error"]
    assert events[-1][1]["kind"] == "unavailable"
    assert events[-1][1]["retryable"] is True


def test_refusal_becomes_error_event(monkeypatch):
    monkeypatch.setattr(llm, "stream_reply", fake_stream(
        llm.ReplyFinished(stop_reason="refusal", input_tokens=10, output_tokens=0),
    ))

    _, body = post({"message": "something off limits"})

    events = parse_sse(body)
    assert events == [("error", events[0][1])]
    assert events[0][1]["kind"] == "refusal"
    assert events[0][1]["retryable"] is False


@pytest.mark.parametrize("message", ["", "   ", "x" * 1001])
def test_rejects_empty_or_too_long_messages(monkeypatch, message):
    monkeypatch.setattr(llm, "stream_reply", fake_stream())  # must never be reached

    response, _ = post({"message": message})

    assert response.status_code == 422

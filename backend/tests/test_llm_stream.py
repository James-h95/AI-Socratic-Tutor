"""Exercise the official SDK against a fake provider stream."""

import json

import anthropic
import httpx2
import pytest
from asgiref.sync import async_to_sync

from tutor import llm


def events(*items):
    return "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in items)


def model_stream(monkeypatch, handler):
    @async_to_sync
    async def collect():
        transport = httpx2.MockTransport(handler)
        async with anthropic.AsyncAnthropic(
            api_key="test-key", http_client=httpx2.AsyncClient(transport=transport), max_retries=0
        ) as client:
            monkeypatch.setattr(llm, "get_client", lambda: client)
            return [item async for item in llm.stream_reply("Tutor", [{"role": "user", "content": "Hi"}])]

    return collect()


def test_provider_fallback_keeps_the_reply_on_one_stream(monkeypatch, settings):
    settings.TUTOR_MODEL = "claude-sonnet-5-5"

    def respond(request):
        payload = json.loads(request.content)
        assert payload["model"] == settings.TUTOR_MODEL
        assert payload["fallbacks"] == "default"
        assert "server-side-fallback-2026-07-01" in request.headers["anthropic-beta"]
        return httpx2.Response(200, text=events(
            ("message_start", {"type": "message_start", "message": {
                "id": "msg_example", "type": "message", "role": "assistant", "model": "claude-sonnet-5",
                "content": [], "usage": {"input_tokens": 10, "output_tokens": 0},
            }}),
            ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {
                "type": "fallback", "from": {"model": settings.TUTOR_MODEL}, "to": {"model": "claude-sonnet-5"},
                "trigger": {"type": "refusal", "category": None},
            }}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("content_block_start", {"type": "content_block_start", "index": 1, "content_block": {
                "type": "text", "text": "",
            }}),
            ("content_block_delta", {"type": "content_block_delta", "index": 1, "delta": {
                "type": "text_delta", "text": "What do you notice?",
            }}),
            ("content_block_stop", {"type": "content_block_stop", "index": 1}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
                               "usage": {"output_tokens": 5}}),
            ("message_stop", {"type": "message_stop"}),
        ), headers={"Content-Type": "text/event-stream"})

    assert model_stream(monkeypatch, respond) == [
        llm.TextDelta("What do you notice?"), llm.ReplyFinished("end_turn", 10, 5)
    ]


@pytest.mark.parametrize(("status", "error_type", "kind"), [
    (429, "rate_limit_error", "rate_limited"),
    (529, "overloaded_error", "overloaded"),
    (200, "rate_limit_error", "rate_limited"),
    (200, "overloaded_error", "overloaded"),
])
def test_provider_busy_errors_are_retryable(monkeypatch, status, error_type, kind):
    def respond(_request):
        body = {"type": "error", "error": {"type": error_type, "message": "Provider detail"}}
        if status == 200:
            return httpx2.Response(200, text=events(("error", body)), headers={"Content-Type": "text/event-stream"})
        return httpx2.Response(status, json=body)

    with pytest.raises(llm.LLMError) as raised:
        model_stream(monkeypatch, respond)

    assert raised.value.kind == kind and raised.value.retryable

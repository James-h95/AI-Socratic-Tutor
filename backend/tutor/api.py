"""HTTP API (Django Ninja). Endpoints are added milestone by milestone."""

import logging
import time
from typing import Annotated

from django.conf import settings
from ninja import NinjaAPI, Schema
from pydantic import StringConstraints

from . import llm
from .sse import ERROR_MESSAGES, format_event, sse_response

logger = logging.getLogger(__name__)

api = NinjaAPI(title="Socratic Tutor API")


class HealthOut(Schema):
    status: str
    tutor_model: str
    assessor_model: str


@api.get("/health", response=HealthOut)
def health(request):
    """Liveness check. Also shows which models are configured (never the key)."""
    return {
        "status": "ok",
        "tutor_model": settings.TUTOR_MODEL,
        "assessor_model": settings.ASSESSOR_MODEL,
    }


# --- M1 streaming spike -------------------------------------------------------
# Proves Django can stream a Claude reply to the browser through the host's
# proxy. Removed once the real chat endpoint exists (M3).

SPIKE_SYSTEM_PROMPT = (
    "You are a friendly science tutor for a 13-14 year old student. "
    "Never give the answer directly: reply in 2-4 short sentences and end with "
    "one guiding question that helps the student think it through."
)

StudentText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class SpikeIn(Schema):
    message: StudentText


async def _spike_events(message: str):
    started = time.monotonic()
    first_token_ms = None
    try:
        async for item in llm.stream_reply(SPIKE_SYSTEM_PROMPT, [{"role": "user", "content": message}]):
            if isinstance(item, llm.TextDelta):
                if first_token_ms is None:
                    first_token_ms = round((time.monotonic() - started) * 1000)
                yield format_event("token", {"text": item.text})
            elif isinstance(item, llm.ReplyFinished):
                if item.stop_reason == "refusal":
                    yield format_event("error", {"kind": "refusal", "message": ERROR_MESSAGES["refusal"], "retryable": False})
                    return
                total_ms = round((time.monotonic() - started) * 1000)
                logger.info(
                    "spike reply: first_token_ms=%s total_ms=%s stop=%s in=%s out=%s",
                    first_token_ms, total_ms, item.stop_reason, item.input_tokens, item.output_tokens,
                )
                yield format_event("done", {
                    "stop_reason": item.stop_reason,
                    "first_token_ms": first_token_ms,
                    "total_ms": total_ms,
                    "output_tokens": item.output_tokens,
                })
    except llm.LLMError as err:
        yield format_event("error", {"kind": err.kind, "message": ERROR_MESSAGES[err.kind], "retryable": err.retryable})


@api.post("/spike/stream")
async def spike_stream(request, payload: SpikeIn):
    """Stream one tutor reply as SSE: `token`* then `done`, or `error`."""
    return sse_response(_spike_events(payload.message))

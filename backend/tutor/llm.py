"""
The only module that talks to the Anthropic SDK.

Everything else in the app calls these functions, so:
- tests can replace them with fakes (no real API calls in tests), and
- SDK exceptions are translated into one app-level error type (LLMError),
  so views never need to import `anthropic`.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

import anthropic
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class TextDelta:
    """A piece of reply text, sent to the browser as soon as it arrives."""

    text: str


@dataclass
class ReplyFinished:
    """The reply is complete. Always the last item a stream yields."""

    stop_reason: str | None  # "end_turn", "max_tokens", "refusal", ...
    input_tokens: int
    output_tokens: int


class LLMError(Exception):
    """A model call failed. `kind` drives what the student is told."""

    def __init__(self, kind: str, retryable: bool, detail: str = ""):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind  # "rate_limited" | "unavailable" | "failed"
        self.retryable = retryable


_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    """One shared async client (it holds a connection pool)."""
    global _client
    if _client is None:
        # The SDK retries 429/5xx/connection errors itself (max_retries) before
        # the stream starts. Once text is flowing, a failure surfaces as an error.
        _client = anthropic.AsyncAnthropic(
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=2,
        )
    return _client


async def stream_reply(system: str, messages: list[dict]) -> AsyncIterator[TextDelta | ReplyFinished]:
    """
    Stream one tutor reply.

    Yields TextDelta items as text arrives, then exactly one ReplyFinished.
    Raises LLMError if the call fails (before or during streaming).
    """
    try:
        async with get_client().messages.stream(
            model=settings.TUTOR_MODEL,
            # Deliberately low: tutor replies to a 13-year-old should be short.
            # This caps runaway cost per call; reply length is set by the prompt.
            max_tokens=settings.TUTOR_MAX_TOKENS,
            # Low effort keeps the silent "thinking" pause before the first word
            # short; the docs recommend low for chat. Tunable via TUTOR_EFFORT.
            output_config={"effort": settings.TUTOR_EFFORT},
            system=system,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield TextDelta(text)
            final = await stream.get_final_message()
    except anthropic.RateLimitError as err:
        logger.warning("LLM rate limited: %s", err)
        raise LLMError("rate_limited", retryable=True, detail=str(err)) from err
    except anthropic.APIStatusError as err:
        logger.error("LLM API error %s: %s", err.status_code, err)
        retryable = err.status_code >= 500
        raise LLMError("unavailable" if retryable else "failed", retryable=retryable, detail=str(err)) from err
    except anthropic.APIConnectionError as err:  # includes timeouts
        logger.error("LLM connection error: %s", err)
        raise LLMError("unavailable", retryable=True, detail=str(err)) from err

    yield ReplyFinished(
        stop_reason=final.stop_reason,
        input_tokens=final.usage.input_tokens,
        output_tokens=final.usage.output_tokens,
    )

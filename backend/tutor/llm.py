"""
The only module that talks to the Anthropic SDK.

Everything else in the app calls these functions, so:
- tests can replace them with fakes (no real API calls in tests), and
- SDK exceptions are translated into one app-level error type (LLMError),
  so views never need to import `anthropic`.
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import TypeVar

import anthropic
from django.conf import settings
from pydantic import BaseModel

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


def _translate(err: anthropic.APIError) -> LLMError:
    """Map SDK exceptions to LLMError. Most specific first."""
    if isinstance(err, anthropic.RateLimitError):
        logger.warning("LLM rate limited: %s", err)
        return LLMError("rate_limited", retryable=True, detail=str(err))
    if isinstance(err, anthropic.APIStatusError):
        logger.error("LLM API error %s: %s", err.status_code, err)
        retryable = err.status_code >= 500
        return LLMError("unavailable" if retryable else "failed", retryable=retryable, detail=str(err))
    if isinstance(err, anthropic.APIConnectionError):  # includes timeouts
        logger.error("LLM connection error: %s", err)
        return LLMError("unavailable", retryable=True, detail=str(err))
    logger.error("LLM error: %s", err)
    return LLMError("failed", retryable=False, detail=str(err))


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
    except anthropic.APIError as err:
        raise _translate(err) from err

    yield ReplyFinished(
        stop_reason=final.stop_reason,
        input_tokens=final.usage.input_tokens,
        output_tokens=final.usage.output_tokens,
    )


Parsed = TypeVar("Parsed", bound=BaseModel)


async def _structured(system: str, prompt: str, schema: type[Parsed], timeout: float, label: str) -> Parsed:
    """
    One call returning JSON that matches `schema` (structured outputs: the API
    constrains the reply to the schema, and the SDK validates it).

    Raises LLMError on failure, refusal or timeout. The whole call, including
    the SDK's own retry, is capped at `timeout` seconds.
    """
    try:
        response = await asyncio.wait_for(
            get_client().with_options(max_retries=1).messages.parse(
                model=settings.ASSESSOR_MODEL,
                max_tokens=2048,
                output_config={"effort": "low"},  # quick, well-defined jobs; no deep reasoning needed
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
            ),
            timeout=timeout,
        )
    except TimeoutError as err:
        logger.error("%s timed out after %ss", label, timeout)
        raise LLMError("unavailable", retryable=True, detail=f"{label} timeout") from err
    except anthropic.APIError as err:
        raise _translate(err) from err
    except ValueError as err:  # output didn't validate against the schema (pydantic.ValidationError)
        logger.error("%s output failed validation: %s", label, err)
        raise LLMError("failed", retryable=False, detail=str(err)) from err

    if response.stop_reason != "end_turn" or response.parsed_output is None:
        logger.error("%s gave no usable output (stop_reason=%s)", label, response.stop_reason)
        raise LLMError("failed", retryable=False, detail=f"stop_reason={response.stop_reason}")
    return response.parsed_output


async def assess(system: str, prompt: str, schema: type[Parsed]) -> Parsed:
    """The per-turn assessor call. Kept short so it can't hold up the tutor's reply for long."""
    return await _structured(system, prompt, schema, settings.ASSESSOR_TIMEOUT_SECONDS, "Assessor")


async def write_summary(system: str, prompt: str, schema: type[Parsed]) -> Parsed:
    """The parent summary's wording. Runs once per session, so it can take a little longer."""
    return await _structured(system, prompt, schema, settings.SUMMARY_TIMEOUT_SECONDS, "Summary")

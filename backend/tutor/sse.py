"""Server-Sent Events helpers.

Wire format (one event):
    event: token
    data: {"text": "Hello"}
    <blank line>

We use SSE over a fetch POST (not EventSource, which can only GET).
"""

import json
from collections.abc import AsyncIterator

from django.http import StreamingHttpResponse

# Stop proxies (nginx, hosting platforms) from buffering the stream, which
# would make the whole reply arrive at once instead of word by word.
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}

# What a student sees for each LLMError kind. Calm, no jargon.
ERROR_MESSAGES = {
    "rate_limited": "The tutor is busy right now. Give it a moment, then try again.",
    "overloaded": "The tutor is busy right now. Give it a moment, then try again.",
    "unavailable": "The tutor got interrupted. Please try again.",
    "failed": "Something went wrong on our side. Please try again.",
    "refusal": "The tutor can't answer that one. Try asking in a different way.",
}


def format_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def sse_response(events: AsyncIterator[str]) -> StreamingHttpResponse:
    response = StreamingHttpResponse(events, content_type="text/event-stream")
    for name, value in SSE_HEADERS.items():
        response[name] = value
    return response

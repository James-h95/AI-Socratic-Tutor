"""Serves the single-page React app for any non-API URL."""

from django.conf import settings
from django.http import HttpResponse


def spa_index(request):
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        return HttpResponse(
            "Frontend not built. Run `npm run build` in frontend/ (or use the Vite dev server on :5173).",
            status=404,
            content_type="text/plain",
        )
    # A plain response, not FileResponse: under ASGI a file stream is a sync
    # iterator Django has to adapt (with a warning), and index.html is tiny.
    return HttpResponse(index.read_bytes(), content_type="text/html")

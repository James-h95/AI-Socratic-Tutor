"""HTTP API (Django Ninja). Endpoints are added milestone by milestone."""

from django.conf import settings
from ninja import NinjaAPI, Schema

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

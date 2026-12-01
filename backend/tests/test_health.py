from django.test import Client


def test_health_returns_ok_and_models():
    response = Client().get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["tutor_model"]
    assert body["assessor_model"]
    assert "key" not in str(body).lower()

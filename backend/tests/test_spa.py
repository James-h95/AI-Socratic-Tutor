from django.test import Client


def test_non_api_urls_serve_react_index(settings, tmp_path):
    (tmp_path / "index.html").write_text("<div id=root></div>")
    settings.FRONTEND_DIST = tmp_path

    for url in ["/", "/session/123"]:
        response = Client().get(url)
        assert response.status_code == 200
        assert b"<div id=root>" in b"".join(response.streaming_content)


def test_missing_build_gives_helpful_404(settings, tmp_path):
    settings.FRONTEND_DIST = tmp_path  # no index.html

    response = Client().get("/")

    assert response.status_code == 404
    assert b"npm run build" in response.content


def test_unknown_api_url_is_not_swallowed_by_spa():
    assert Client().get("/api/does-not-exist").status_code == 404

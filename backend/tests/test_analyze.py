from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

JPEG = b"\xff\xd8\xff" + b"fake-jpeg-body"
PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-body"
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"fake-webp-body"


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_analyze_jpeg_returns_mock_result() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("meal.jpg", JPEG, "image/jpeg")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "meal.jpg"
    assert body["content_type"] == "image/jpeg"
    assert body["foods"]
    assert body["total_calories"] == sum(food["calories"] for food in body["foods"])


def test_analyze_accepts_png_and_webp() -> None:
    cases = [("image/png", PNG), ("image/webp", WEBP)]
    for content_type, payload in cases:
        response = client.post(
            "/api/v1/analyze",
            files={"file": ("meal", payload, content_type)},
        )
        assert response.status_code == 200, content_type


def test_analyze_rejects_unsupported_type() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("meal.gif", b"fake-gif-bytes", "image/gif")},
    )
    assert response.status_code == 415


def test_analyze_rejects_content_type_mismatch() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("spoofed.jpg", b"not-an-image", "image/jpeg")},
    )
    assert response.status_code == 415


def test_analyze_rejects_oversized_file() -> None:
    oversized = JPEG + b"x" * (10 * 1024 * 1024)
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("big.jpg", oversized, "image/jpeg")},
    )
    assert response.status_code == 413


def test_analyze_rejects_empty_file() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert response.status_code == 400


def test_analyze_requires_file() -> None:
    response = client.post("/api/v1/analyze")
    assert response.status_code == 422


def test_cors_allows_configured_origin() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("meal.jpg", JPEG, "image/jpeg")},
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_preflight_allows_post() -> None:
    response = client.options(
        "/api/v1/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "POST" in response.headers["access-control-allow-methods"]


def test_cors_omits_header_for_disallowed_origin() -> None:
    response = client.post(
        "/api/v1/analyze",
        files={"file": ("meal.jpg", JPEG, "image/jpeg")},
        headers={"Origin": "http://evil.example"},
    )
    assert "access-control-allow-origin" not in response.headers

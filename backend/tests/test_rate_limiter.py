from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.security import rate_limiter


def _make_client(max_requests: int, window_seconds: int = 60) -> TestClient:
    app = FastAPI()
    app.add_middleware(rate_limiter.RateLimitMiddleware, max_requests=max_requests, window_seconds=window_seconds)

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return TestClient(app)


def test_allows_requests_under_the_limit():
    client = _make_client(max_requests=3)
    for _ in range(3):
        assert client.get("/ping").status_code == 200


def test_blocks_requests_over_the_limit():
    client = _make_client(max_requests=3)
    for _ in range(3):
        assert client.get("/ping").status_code == 200
    response = client.get("/ping")
    assert response.status_code == 429

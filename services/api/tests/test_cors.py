"""Testes de CORS restrito da API ARTIFEX."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_cors_allows_loopback_frontend_origin() -> None:
    response = client.get(
        "/v1/health",
        headers={"Origin": "http://127.0.0.1:5173"},
    )
    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    )


def test_cors_allows_localhost_frontend_origin() -> None:
    response = client.get(
        "/v1/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    )


def test_cors_rejects_unknown_origin() -> None:
    response = client.get(
        "/v1/health",
        headers={"Origin": "https://example.com"},
    )
    # Origem desconhecida não recebe header de origem permitido.
    assert response.headers.get("access-control-allow-origin") != "https://example.com"


def test_cors_does_not_reflect_arbitrary_origin() -> None:
    response = client.get(
        "/v1/health",
        headers={"Origin": "https://evil.example.com"},
    )
    assert (
        response.headers.get("access-control-allow-origin")
        != "https://evil.example.com"
    )

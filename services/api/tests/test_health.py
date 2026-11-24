"""Testes da rota /v1/health."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "artifex-api"
    assert body["version"] == "0.1.0"
    assert "checkedAt" in body


def test_health_does_not_claim_engines_ready() -> None:
    """A rota de saúde não deve declarar motor pronto."""
    response = client.get("/v1/health")
    body = response.json()
    assert "engines" not in body
    assert "engineCount" not in body

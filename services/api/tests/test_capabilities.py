"""Testes da rota /v1/capabilities."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_capabilities_returns_schema_version() -> None:
    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    body = response.json()
    assert body["schemaVersion"] == "1.0"
    assert datetime.fromisoformat(body["checkedAt"]).utcoffset() == timedelta(0)
    assert "environment" in body
    assert "engineCount" in body
    assert "engines" in body


def test_assistant_and_generation_are_unavailable_in_foundation() -> None:
    response = client.get("/v1/capabilities")
    body = response.json()
    assert body["assistant"] == {
        "status": "unavailable",
        "reason": "CODEX_BRIDGE_NOT_CONFIGURED",
    }
    assert body["generation"] == {
        "status": "unavailable",
        "reason": "ADAPTERS_NOT_CONFIGURED",
    }


def test_capabilities_engines_are_unknown_not_ready() -> None:
    """Sem runtime verificado, engines não podem aparecer como 'available'."""
    response = client.get("/v1/capabilities")
    body = response.json()
    assert body["engineCount"] == len(body["engines"])
    for engine in body["engines"]:
        assert engine["status"] == "unknown"
        assert engine["reason"] == "RUNTIME_NOT_DISCOVERED"
        assert engine["id"]
        assert engine["displayName"]


def test_capabilities_engines_have_unique_ids() -> None:
    response = client.get("/v1/capabilities")
    body = response.json()
    ids = [e["id"] for e in body["engines"]]
    assert len(ids) == len(set(ids))

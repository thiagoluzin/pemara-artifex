from __future__ import annotations

import sys
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.assistant.bridge import CodexBridge
from app.assistant import process
from app.config import settings
from app.main import create_app

ORIGIN = f"http://127.0.0.1:{settings.web_port}"
TOKEN = "test-only-capability"
HEADERS = {
    "origin": ORIGIN,
    "x-artifex-bridge-token": TOKEN,
    "sec-fetch-site": "same-origin",
}
POST_URL = "/v1/codex/turns"


def uuid() -> str:
    return str(uuid4())


def test_windows_resolves_the_installed_codex_when_api_path_is_stale(monkeypatch, tmp_path):
    package = tmp_path / "OpenAI.Codex"
    command = package / "app/resources/codex.exe"
    command.parent.mkdir(parents=True)
    command.touch()
    monkeypatch.setattr(process, "os", SimpleNamespace(name="nt", environ={"SystemRoot": str(tmp_path)}))
    monkeypatch.setattr(process.shutil, "which", lambda name: None)
    monkeypatch.setattr(process.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(process.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout=str(package) + "\n"))

    assert process.executable()[:4] == (str(command), "app-server", "--listen", "stdio://")
    command.unlink()
    with pytest.raises(FileNotFoundError):
        process.executable()


def payload(prompt="Produza uma ideia para um farol.", **values):
    return {
        "conversationId": uuid(),
        "requestId": uuid(),
        "module": "cinema",
        "prompt": prompt,
        **values,
    }


def url_for(data):
    return f"{POST_URL}/{data['conversationId']}/{data['requestId']}"


def submit(client, data):
    response = client.post(POST_URL, json=data, headers=HEADERS)
    assert response.status_code == 202
    return response.json()


def wait_for(client, data, when):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        response = client.get(url_for(data), headers=HEADERS)
        assert response.status_code == 200
        view = response.json()
        if when(view):
            return view
        sleep(0.025)
    pytest.fail("O pedido de teste não atingiu o estado esperado")


@pytest.fixture
def session(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "bridge_token", TOKEN)
    fixture_path = Path(__file__).parent / "fixtures" / "app_server.py"
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]))
    # O subprocesso usa o mesmo contrato sem o PYTHONPATH ou as credenciais do host.
    fixture_command = (
        sys.executable,
        "-c",
        f"import sys, runpy; sys.path.insert(0, {str(Path(__file__).parents[1])!r}); runpy.run_path({str(fixture_path)!r}, run_name='__main__')",
    )

    def factory(account="chatgpt"):
        bridge = CodexBridge(True, lambda: (*fixture_command, account))
        return TestClient(
            create_app(bridge, data_root=tmp_path), base_url=ORIGIN
        ), bridge

    return factory


def test_real_transport_contract_streams_and_preserves_thread_context(session):
    client, bridge = session()
    with client:
        public = client.get("/v1/capabilities")
        assert public.json()["assistant"]["status"] == "unavailable"
        assert bridge.server is None
        ready = client.get("/v1/capabilities", headers=HEADERS)
        assert ready.json()["assistant"] == {
            "status": "available",
            "reason": "CODEX_SESSION_READY",
        }
        assert ready.json()["generation"]["status"] == "unavailable"
        assert "PRIVATE_ACCOUNT" not in ready.text

        first = payload(preferences={"durationSeconds": 30, "format": "16:9"})
        assert submit(client, first)["status"] == "pending"
        partial = wait_for(client, first, lambda turn: turn["text"] == "O farol")
        assert partial["status"] == "running"
        assert submit(client, first)["requestId"] == first["requestId"]
        changed = {**first, "prompt": "Outro texto"}
        assert client.post(POST_URL, json=changed, headers=HEADERS).status_code == 409
        assert (
            client.post(POST_URL, json=payload(), headers=HEADERS).json()["error"][
                "code"
            ]
            == "CODEX_BUSY"
        )
        final = wait_for(client, first, lambda turn: turn["status"] == "completed")
        assert (
            final["text"] == "O farol acende. Resposta 1. Preferência de 30 s recebida."
        )

        second = payload(
            conversationId=first["conversationId"], previousRequestId=first["requestId"]
        )
        submit(client, second)
        followup = wait_for(client, second, lambda turn: turn["status"] == "completed")
        assert followup["text"] == "O farol acende. Resposta 2."
        assert followup["contextReset"] is False

        image = payload(module="imago")
        submit(client, image)
        other = wait_for(client, image, lambda turn: turn["status"] == "completed")
        assert other["text"] == "O farol acende. Resposta 1."


def test_cancels_only_the_requested_turn(session):
    client, _ = session()
    with client:
        request = payload("Fixture de cancelamento")
        submit(client, request)
        wait_for(client, request, lambda turn: turn["status"] == "running")
        wrong = {**request, "conversationId": uuid()}
        assert (
            client.post(f"{url_for(wrong)}/cancel", headers=HEADERS).status_code == 404
        )
        canceled = client.post(f"{url_for(request)}/cancel", headers=HEADERS)
        assert canceled.json()["status"] == "cancelling"
        wait_for(client, request, lambda turn: turn["status"] == "canceled")
        assert submit(client, request)["status"] == "canceled"


def test_process_disconnect_requires_a_new_thread_without_replaying(session):
    client, _ = session()
    with client:
        first = payload("Fixture de queda")
        submit(client, first)
        lost = wait_for(client, first, lambda turn: turn["status"] == "failed")
        assert lost["error"] == "CODEX_CONNECTION_LOST"
        assert submit(client, first)["status"] == "failed"
        assert (
            client.get("/v1/capabilities", headers=HEADERS).json()["assistant"][
                "status"
            ]
            == "available"
        )
        second = payload(
            conversationId=first["conversationId"], previousRequestId=first["requestId"]
        )
        submit(client, second)
        recovered = wait_for(client, second, lambda turn: turn["status"] == "completed")
        assert recovered["contextReset"] is True


@pytest.mark.parametrize(
    "account,code",
    [("none", "CODEX_LOGIN_REQUIRED"), ("apiKey", "CODEX_ACCOUNT_UNSUPPORTED")],
)
def test_unavailable_account_prevents_turn_start(session, account, code):
    client, _ = session(account)
    with client:
        capability = client.get("/v1/capabilities", headers=HEADERS).json()["assistant"]
        assert capability == {"status": "unavailable", "reason": code}
        request = payload()
        submit(client, request)
        assert (
            wait_for(client, request, lambda turn: turn["status"] == "failed")["error"]
            == code
        )


def test_provider_errors_are_redacted(session):
    client, _ = session()
    with client:
        request = payload("Fixture de limite")
        submit(client, request)
        view = wait_for(client, request, lambda turn: turn["status"] == "failed")
        assert view["error"] == "CODEX_USAGE_LIMIT"
        assert "PRIVATE_DIAGNOSTIC" not in str(view)


def test_chat_requires_host_capability_and_exact_origin(session):
    client, bridge = session()
    with client:
        data = payload()
        for override in (
            {"x-artifex-bridge-token": "wrong"},
            {"origin": "https://external.example"},
            {"origin": "null"},
            {"sec-fetch-site": "same-site"},
            {"host": f"rebound.example:{settings.web_port}"},
        ):
            response = client.post(POST_URL, json=data, headers={**HEADERS, **override})
            assert response.status_code == 403
        assert client.get(url_for(data)).status_code == 403
        assert bridge.server is None


def test_chat_checks_body_size_and_forbids_extra_fields(session):
    client, bridge = session()
    with client:
        response = client.post(POST_URL, json=payload("x" * 262144), headers=HEADERS)
        assert response.status_code == 413
        for data in (
            payload(prompt="   "),
            payload(cwd="PRIVATE_PATH"),
            payload(module="imago", preferences={"durationSeconds": 30}),
            payload(preferences={"durationSeconds": "10"}),
        ):
            response = client.post(POST_URL, json=data, headers=HEADERS)
            assert response.status_code == 422
            assert "PRIVATE_PATH" not in response.text
        assert bridge.server is None


def test_bridge_limits_turn_admissions(session, monkeypatch):
    monkeypatch.setattr("app.assistant.bridge.MAX_TURNS_PER_MINUTE", 1)
    client, _ = session()
    with client:
        data = payload("Fixture de cancelamento")
        submit(client, data)
        wait_for(client, data, lambda turn: turn["status"] == "running")
        client.post(f"{url_for(data)}/cancel", headers=HEADERS)
        wait_for(client, data, lambda turn: turn["status"] == "canceled")
        response = client.post(POST_URL, json=payload(), headers=HEADERS)
        assert response.status_code == 429
        assert submit(client, data)["status"] == "canceled"


def test_timeout_and_restart_recover_metadata_without_resubmitting(session, monkeypatch):
    monkeypatch.setattr("app.assistant.bridge.TURN_TIMEOUT", 0.15)
    client, _ = session()
    with client:
        data = payload("Fixture de timeout")
        submit(client, data)
        expired = wait_for(client, data, lambda turn: turn["status"] == "failed")
        assert expired["error"] == "CODEX_TIMEOUT"
    reopened, bridge = session()
    with reopened:
        recovered = reopened.get(url_for(data), headers=HEADERS).json()
        assert recovered["status"] == "failed"
        assert recovered["error"] == "CODEX_TIMEOUT"
        assert recovered["text"] == "" and recovered["contextReset"]
        assert submit(reopened, data) == recovered
        wrong = {**data, "conversationId": uuid()}
        assert reopened.get(url_for(wrong), headers=HEADERS).status_code == 404
        assert reopened.post(POST_URL, json=wrong, headers=HEADERS).status_code == 409
        assert bridge.server is None
        assert reopened.get("/v1/projects", headers=HEADERS).status_code == 200


def test_restart_during_running_turn_returns_interrupted_receipt(session):
    client, _ = session()
    with client:
        data = payload("Fixture de cancelamento")
        submit(client, data)
        wait_for(client, data, lambda turn: turn["status"] == "running")
    reopened, bridge = session()
    with reopened:
        recovered = reopened.get(url_for(data), headers=HEADERS).json()
        assert recovered["error"] == "CODEX_TURN_INTERRUPTED"
        assert recovered["status"] == "failed" and recovered["contextReset"]
        assert submit(reopened, data) == recovered
        assert bridge.server is None

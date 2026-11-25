from time import monotonic, sleep
from uuid import uuid4

import pytest

from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.persistence.database import Database
from app.timeline.assistant import TimelineAgent

from .test_generation import serve_artifex


def _create(http, path, **fields):
    response = http.post(path, json={"requestId": str(uuid4()), **fields})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("revision", [False, True], ids=["shot", "revision"])
def test_draft_is_scoped_persisted_and_never_queues_media(
    tmp_path, monkeypatch, revision
):
    db = Database(tmp_path / "data")
    service = GenerationService(db, EngineRegistry(None))
    timeline_agent = TimelineAgent(db)
    with serve_artifex(db, service, monkeypatch, timeline_agent=timeline_agent) as http:
        first = _create(http, "/v1/projects", name="Farol da Maré", kind="film")["id"]
        second = _create(http, "/v1/projects", name="Outro projeto", kind="film")["id"]
        path = f"/v1/projects/{first}"
        scene = _create(
            http, f"{path}/scenes", title="Luz da maré", expectedRevision=1
        )["entityId"]
        take = _create(
            http,
            f"{path}/scenes/{scene}/takes",
            title="Plano aberto",
            expectedRevision=2,
        )["entityId"]
        foreign = _create(
            http,
            f"/v1/projects/{second}/scenes",
            title="Cena do outro projeto",
            expectedRevision=1,
        )["entityId"]
        turn = {
            "conversationId": str(uuid4()),
            "requestId": str(uuid4()),
            "module": "cinema",
            "prompt": "Revisar take" if revision else "Propor plano para Luz da maré",
            "draftProposal": {
                "projectId": first,
                "userApproval": True,
                **({"takeId": take} if revision else {"sceneId": scene}),
            },
        }
        auth = {"X-Artifex-MCP-Token": service.mcp_token}
        tool_path = "/v1/internal/artifex-mcp"
        args = {
            "authorizationId": turn["requestId"],
            "sceneId": foreign,
            "title": "Plano",
            "direction": "Direção",
        }
        outside_turn = http.post(
            tool_path,
            headers=auth,
            json={"name": "artifex_propose_shot", "arguments": args},
        )
        assert outside_turn.status_code == 403
        invalid = http.post(
            tool_path,
            headers=auth,
            json={
                "name": "artifex_propose_shot",
                "arguments": args | {"projectId": second},
            },
        )
        assert invalid.status_code == 422
        wrong_target = {
            **turn,
            "draftProposal": {
                "projectId": first,
                "userApproval": True,
                "sceneId": foreign,
            },
        }
        assert http.post("/v1/codex/turns", json=wrong_target).status_code == 404
        before = http.get(path).json()
        accepted = http.post("/v1/codex/turns", json=turn)
        assert accepted.status_code == 202, accepted.text
        url = f"/v1/codex/turns/{turn['conversationId']}/{turn['requestId']}"
        deadline = monotonic() + 10
        while monotonic() < deadline:
            view = http.get(url).json()
            if view["status"] in {"completed", "failed"}:
                break
            sleep(0.05)
        assert view["status"] == "completed", view
        draft = view["draftResult"]
        assert draft["proposalId"] == turn["requestId"] and draft["status"] == "PENDING"
        assert draft["takeId" if revision else "sceneId"] == (
            take if revision else scene
        )
        assert http.get(f"/v1/codex/projects/{first}/drafts").json() == {
            "items": [draft]
        }
        assert http.get(f"/v1/codex/projects/{second}/drafts").json() == {"items": []}
        assert http.get(path).json() == before
        assert (
            http.get("/v1/generations", params={"projectId": first}).json()["items"]
            == []
        )
        crossed = {
            **turn,
            "requestId": str(uuid4()),
            "draftProposal": {
                "projectId": second,
                "userApproval": True,
                "sceneId": foreign,
            },
        }
        assert http.post("/v1/codex/turns", json=crossed).status_code == 409

    with serve_artifex(db, service, monkeypatch, timeline_agent=timeline_agent) as http:
        assert http.get(url).json()["draftResult"] == draft
        assert http.post("/v1/codex/turns", json=crossed).status_code == 409
        assert http.get(f"/v1/codex/projects/{first}/drafts").json()["items"] == [draft]

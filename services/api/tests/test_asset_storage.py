from __future__ import annotations

import json
from uuid import uuid4

from app.persistence.database import Database, utc_now

from . import test_workspace
from .test_workspace import IMAGE, REPO, create_project, new_request, upload

workspace = test_workspace.workspace
SECOND_IMAGE = REPO / "apps/web/src/assets/demo/jardim-de-pedra.webp"


def test_archive_restore_and_delete_asset_updates_library_cover_and_disk(workspace):
    client, data = workspace
    project = create_project(client, "Acervo de Mídia")
    pid = project["id"]

    first = upload(client, pid, "primeira.webp", IMAGE.read_bytes(), "image/webp")
    assert first.status_code == 201, first.text
    asset_a = first.json()

    second = upload(client, pid, "segunda.webp", SECOND_IMAGE.read_bytes(), "image/webp")
    assert second.status_code == 201, second.text
    asset_b = second.json()

    # Inicialmente a capa do projeto aponta para a mídia mais recente (asset_b).
    listed = client.get("/v1/projects").json()["items"]
    assert listed[0]["coverUrl"] == asset_b["thumbnailUrl"]

    # Arquiva asset_b -> some de Ativos, aparece em Arquivados, capa volta para asset_a.
    archive_req = new_request(archived=True)
    archived = client.patch(f"/v1/assets/{asset_b['id']}", json=archive_req)
    assert archived.status_code == 200, archived.text
    assert archived.json()["archivedAt"] is not None
    # Replay idempotente
    assert client.patch(f"/v1/assets/{asset_b['id']}", json=archive_req).json() == archived.json()

    active_ids = {
        item["id"] for item in client.get("/v1/assets", params={"projectId": pid}).json()["items"]
    }
    assert active_ids == {asset_a["id"]}
    archived_ids = {
        item["id"]
        for item in client.get("/v1/assets", params={"projectId": pid, "status": "archived"}).json()["items"]
    }
    assert archived_ids == {asset_b["id"]}

    listed_after = client.get("/v1/projects").json()["items"]
    assert listed_after[0]["coverUrl"] == asset_a["thumbnailUrl"]

    history_actions = [
        entry["action"] for entry in client.get(f"/v1/projects/{pid}/history").json()["items"]
    ]
    assert "asset.archived" in history_actions

    # Restaura asset_b
    restored = client.patch(
        f"/v1/assets/{asset_b['id']}", json=new_request(archived=False)
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["archivedAt"] is None
    assert {
        item["id"] for item in client.get("/v1/assets", params={"projectId": pid}).json()["items"]
    } == {asset_a["id"], asset_b["id"]}

    # Apaga asset_b definitivamente -> apaga do banco e do disco, com replay idempotente.
    bundle = data / "projects" / pid / "assets" / asset_b["id"]
    assert bundle.is_dir()
    delete_req = new_request()
    deleted = client.post(f"/v1/assets/{asset_b['id']}/delete", json=delete_req)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"assetId": asset_b["id"], "projectId": pid, "deleted": True}
    assert not bundle.exists()
    assert client.get(f"/v1/assets/{asset_b['id']}").status_code == 404
    assert client.get(asset_b["previewUrl"]).status_code == 404
    assert client.post(f"/v1/assets/{asset_b['id']}/delete", json=delete_req).json() == deleted.json()


def test_asset_delete_blocks_when_in_use_or_project_archived(workspace):
    client, data = workspace
    project = create_project(client, "Vínculos de Mídia")
    pid = project["id"]
    asset = upload(client, pid, "referencia.webp", IMAGE.read_bytes(), "image/webp").json()
    asset_other = upload(client, pid, "livre.webp", SECOND_IMAGE.read_bytes(), "image/webp").json()

    # Vincula asset em um clipe da timeline e asset_other em um personagem.
    now = utc_now()
    timeline_id = str(uuid4())
    track_id = str(uuid4())
    clip_id = str(uuid4())
    character_id = str(uuid4())
    with Database(data).transaction(write=True) as conn:
        conn.execute(
            "INSERT INTO timelines (id, project_id, name, width, height, fps_numerator, fps_denominator, revision, created_at) VALUES (?, ?, ?, 1280, 720, 24, 1, 1, ?)",
            (timeline_id, pid, "Principal", now),
        )
        conn.execute(
            "INSERT INTO tracks (id, timeline_id, kind, position, name) VALUES (?, ?, 'video', 0, 'V1')",
            (track_id, timeline_id),
        )
        conn.execute(
            "INSERT INTO clips (id, track_id, asset_id, source_start_frames, source_end_frames, timeline_start_frames) VALUES (?, ?, ?, 0, 24, 0)",
            (clip_id, track_id, asset["id"]),
        )
        conn.execute(
            "INSERT INTO characters (id, project_id, name, contract_json, references_json, created_at) VALUES (?, ?, 'Protagonista', '{}', ?, ?)",
            (character_id, pid, json.dumps([asset_other["id"]]), now),
        )

    blocked_clip = client.post(f"/v1/assets/{asset['id']}/delete", json=new_request())
    assert blocked_clip.status_code == 409
    assert blocked_clip.json()["error"]["code"] == "ASSET_IN_USE"
    assert (data / "projects" / pid / "assets" / asset["id"]).is_dir()

    blocked_char = client.post(f"/v1/assets/{asset_other['id']}/delete", json=new_request())
    assert blocked_char.status_code == 409
    assert blocked_char.json()["error"]["code"] == "ASSET_IN_USE"

    # Both links remain meaningful after the current timeline and default look change.
    with Database(data).transaction(write=True) as conn:
        conn.execute(
            "INSERT INTO timeline_revisions VALUES (?,?,?,?,?)",
            (timeline_id, 1, "manual", json.dumps({"clips": [{"assetId": asset["id"]}]}), now),
        )
        conn.execute("DELETE FROM clips WHERE id=?", (clip_id,))
        conn.execute(
            "UPDATE characters SET references_json='[]', contract_json=? WHERE id=?",
            (json.dumps({"sceneLooks": {"scene": {"referenceAssetIds": [asset_other["id"]]}}}), character_id),
        )
    for linked in (asset, asset_other):
        response = client.post(f"/v1/assets/{linked['id']}/delete", json=new_request())
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "ASSET_IN_USE"

    # Arquiva o projeto e verifica bloqueio de mutações nas mídias dele.
    rev = client.get(f"/v1/projects/{pid}").json()["project"]["revision"]
    assert (
        client.patch(
            f"/v1/projects/{pid}", json=new_request(expectedRevision=rev, archived=True)
        ).status_code
        == 200
    )
    blocked_archived = client.patch(
        f"/v1/assets/{asset['id']}", json=new_request(archived=True)
    )
    assert blocked_archived.status_code == 409
    assert blocked_archived.json()["error"]["code"] == "ITEM_ARCHIVED"

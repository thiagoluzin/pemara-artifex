from __future__ import annotations

import hashlib
import io
import os
import shutil
import sqlite3
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.assistant.project_tools import ProjectScope, ProjectTools, SceneListInput
from app.config import settings
from app.main import create_app
from app.persistence.database import APPLICATION_ID, MIGRATIONS, Database, _apply_sql
from app.workspace.errors import WorkspaceError

REPO = Path(__file__).resolve().parents[3]
IMAGE = REPO / "apps/web/src/assets/demo/atlas-boreal.webp"
TOKEN = "workspace-test-capability"
ORIGIN = f"http://127.0.0.1:{settings.web_port}"
HEADERS = {
    "Origin": ORIGIN,
    "X-Artifex-Bridge-Token": TOKEN,
    "Sec-Fetch-Site": "same-origin",
}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "bridge_token", TOKEN)
    monkeypatch.setattr(settings, "codex_enabled", False)
    root = tmp_path / "data"
    with TestClient(
        create_app(data_root=root, archive_root=tmp_path / "archive"), base_url=ORIGIN, headers=HEADERS
    ) as client:
        yield client, root


def new_request(**data):
    return {"requestId": str(uuid4()), **data}


def create_project(client, name="História do Farol"):
    response = client.post("/v1/projects", json=new_request(name=name, kind="series"))
    assert response.status_code == 201, response.text
    return response.json()


def change(client, method, path, revision, **fields):
    response = client.request(
        method, path, json=new_request(expectedRevision=revision, **fields)
    )
    assert response.status_code in (200, 201), response.text
    return response.json()


def upload(
    client, project_id, filename, data, mime="application/octet-stream", request_id=None
):
    return client.post(
        "/v1/assets",
        params={
            "projectId": project_id,
            "requestId": request_id or str(uuid4()),
            "filename": filename,
        },
        content=data,
        headers={"Content-Type": mime},
    )


def test_migrations_and_optimistic_outline_with_history(workspace):
    client, root = workspace
    project = create_project(client)
    path = f"/v1/projects/{project['id']}"
    episode = change(client, "POST", path + "/episodes", 1, title="A primeira noite")
    scene_a = change(
        client,
        "POST",
        path + "/scenes",
        2,
        title="Chegada",
        episodeId=episode["entityId"],
        durationSeconds=10,
    )
    scene_b = change(
        client,
        "POST",
        path + "/scenes",
        3,
        title="Farol",
        episodeId=episode["entityId"],
    )
    take_a = change(
        client,
        "POST",
        f"{path}/scenes/{scene_a['entityId']}/takes",
        4,
        title="Plano aberto",
    )
    take_b = change(
        client,
        "POST",
        f"{path}/scenes/{scene_a['entityId']}/takes",
        5,
        title="Detalhe",
        direction="Contraluz",
    )
    change(
        client,
        "POST",
        f"{path}/scenes/{scene_b['entityId']}/takes",
        6,
        title="Vista do mar",
    )
    take_path = f"{path}/takes/{take_b['entityId']}"
    update = new_request(expectedRevision=7, title="Detalhe da lente", position=0)
    edited = client.patch(take_path, json=update)
    assert edited.status_code == 200
    assert client.patch(take_path, json=update).json() == edited.json()
    assert (
        client.patch(take_path, json={**update, "title": "Tentativa diferente"}).json()[
            "error"
        ]["code"]
        == "REQUEST_ID_CONFLICT"
    )
    stale = client.patch(
        take_path, json=new_request(expectedRevision=7, title="Revisão antiga")
    )
    assert (
        stale.status_code == 409
        and stale.json()["error"]["details"]["currentRevision"] == 8
    )
    assert (
        client.patch(
            take_path, json=new_request(expectedRevision=8, position=20)
        ).status_code
        == 422
    )
    change(client, "PATCH", take_path, 8, archived=True)
    change(client, "PATCH", path, 9, archived=True)
    detail = client.get(path).json()
    assert detail["project"]["archivedAt"] and detail["project"]["revision"] == 10
    assert len(detail["scenes"]) == 2 and len(detail["takes"]) == 3
    takes = [take for take in detail["takes"] if take["sceneId"] == scene_a["entityId"]]
    assert [take["id"] for take in takes] == [take_b["entityId"], take_a["entityId"]]
    assert takes[0]["archivedAt"] and takes[0]["title"] == "Detalhe da lente"
    assert client.get("/v1/projects").json()["items"] == []
    assert (
        client.get("/v1/projects?status=archived").json()["items"][0]["project"]["id"]
        == project["id"]
    )
    before = client.get(path + "/history", params={"beforeRevision": 9}).json()[
        "items"
    ][0]
    assert before["changes"]["before"]["title"] == "Detalhe"
    assert before["changes"]["after"]["title"] == "Detalhe da lente"
    assert len(before["changes"]["positions"]) == 2
    assert (
        client.post(
            path + "/scenes", json=new_request(expectedRevision=10, title="Bloqueada")
        ).json()["error"]["code"]
        == "ITEM_ARCHIVED"
    )
    change(client, "PATCH", path, 10, archived=False)
    change(client, "PATCH", take_path, 11, archived=False)
    assert not next(
        take
        for take in client.get(path).json()["takes"]
        if take["id"] == take_b["entityId"]
    )["archivedAt"]

    with closing(sqlite3.connect(root / "artifex.sqlite")) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert conn.execute("PRAGMA application_id").fetchone() == (APPLICATION_ID,)
        assert conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(version,) for version in range(1, len(MIGRATIONS) + 1)]
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_camera_plan_is_validated_versioned_and_preserved(workspace):
    client, root = workspace
    project = create_project(client)
    path = f"/v1/projects/{project['id']}"
    scene = change(client, "POST", path + "/scenes", 1, title="Embarque")
    scene_path = f"{path}/scenes/{scene['entityId']}"
    pose = {
        "azimuthDeg": -170,
        "elevationDeg": 8,
        "distanceM": 6,
        "lensMm": 35,
        "targetHeightM": 1.15,
    }
    plan = {
        "schemaVersion": "1.0",
        "opening": pose,
        "closing": pose | {"azimuthDeg": 170, "lensMm": 50},
    }
    assert client.get(path).json()["scenes"][0]["cameraPlan"] is None
    for invalid in (
        plan | {"schemaVersion": "2.0"},
        plan | {"opening": pose | {"distanceM": 1}},
        plan | {"opening": pose | {"lensMm": "35"}},
        plan | {"closing": pose | {"extra": True}},
    ):
        response = client.patch(
            scene_path, json=new_request(expectedRevision=2, cameraPlan=invalid)
        )
        assert response.status_code == 422, response.text
    write = new_request(expectedRevision=2, cameraPlan=plan)
    saved = client.patch(scene_path, json=write)
    assert saved.status_code == 200, saved.text
    assert saved.json()["projectRevision"] == 3
    assert client.patch(scene_path, json=write).json() == saved.json()
    concurrent = client.patch(
        scene_path, json=new_request(expectedRevision=2, cameraPlan=plan)
    )
    assert concurrent.status_code == 409
    history = client.get(path + "/history").json()["items"][0]
    assert history["changes"]["before"]["cameraPlan"] is None
    assert history["changes"]["after"]["cameraPlan"] == plan
    tools = ProjectTools(Database(root))
    authorization = uuid4()
    tools.activate(ProjectScope(authorization, UUID(project["id"]), None, None, None))
    scoped = SceneListInput(authorizationId=authorization, sceneId=scene["entityId"])
    assert tools.tool("artifex_list_scenes", scoped)["scene"]["cameraPlan"] == plan
    with pytest.raises(WorkspaceError, match="PROJECT_SCOPE_REQUIRED"):
        tools.tool(
            "artifex_list_scenes",
            SceneListInput(authorizationId=uuid4(), sceneId=scene["entityId"]),
        )
    change(client, "PATCH", scene_path, 3, direction="Entrar pelo convés")
    change(client, "PATCH", scene_path, 4, archived=True)
    read_only = client.patch(
        scene_path, json=new_request(expectedRevision=5, cameraPlan=plan)
    )
    assert read_only.status_code == 409
    assert client.get(path).json()["scenes"][0]["cameraPlan"] == plan


def test_cross_project_ids_validation_and_origin(workspace):
    client, _ = workspace
    one = create_project(client, "Projeto A")
    two = create_project(client, "Projeto B")
    one_url = f"/v1/projects/{one['id']}"
    episode = change(client, "POST", one_url + "/episodes", 1, title="Episódio A")
    response = client.post(
        f"/v1/projects/{two['id']}/scenes",
        json=new_request(
            expectedRevision=1, title="Escopo inválido", episodeId=episode["entityId"]
        ),
    )
    assert response.status_code == 404
    assert client.get(f"/v1/projects/{two['id']}").json()["project"]["revision"] == 1
    assert client.get("/v1/projects/id-invalido").status_code == 422
    assert client.get("/v1/projects/" + str(uuid4())).status_code == 404
    assert (
        client.post(
            "/v1/projects",
            json=new_request(name="Projeto C", kind="series", path="PRIVATE_PATH"),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/projects", json=new_request(name="X" * 50000, kind="series")
        ).status_code
        == 413
    )
    for headers in (
        {"Origin": "https://example.com"},
        {"X-Artifex-Bridge-Token": ""},
        {"Sec-Fetch-Site": "cross-site"},
    ):
        assert client.get("/v1/projects", headers=headers).status_code == 403
        assert (
            client.post(
                "/v1/projects",
                json=new_request(name="Bloqueado", kind="film"),
                headers=headers,
            ).status_code
            == 403
        )


def test_list_pagination_and_concurrent_revision(workspace):
    client, _ = workspace
    old = create_project(client, "Pôr do sol")
    new = create_project(client, "Música da noite")
    first = client.get("/v1/projects?limit=1").json()
    assert first["items"][0]["project"]["id"] == new["id"]
    second = client.get(
        "/v1/projects", params={"cursor": first["nextCursor"], "limit": 1}
    ).json()
    assert (
        second["items"][0]["project"]["id"] == old["id"]
        and second["nextCursor"] is None
    )
    assert client.get("/v1/projects?cursor=malformado").status_code == 422
    assert (
        client.get("/v1/projects?search=musica").json()["items"][0]["project"]["id"]
        == new["id"]
    )

    def rename(title):
        return client.patch(
            f"/v1/projects/{old['id']}",
            json=new_request(expectedRevision=1, name=title),
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(rename, ["Título 1", "Título 2"])) == [200, 409]


def test_upload_mime_paths_duplicates_limit_and_authorized_previews(
    workspace, monkeypatch
):
    client, root = workspace
    project = create_project(client)
    data = IMAGE.read_bytes()
    request_id = str(uuid4())
    first = upload(client, project["id"], "Aurora.webp", data, "image/webp", request_id)
    assert first.status_code == 201, first.text
    asset = first.json()
    assert asset["sha256"] == hashlib.sha256(data).hexdigest() and asset["width"] == 576
    assert (
        upload(
            client, project["id"], "Aurora.webp", data, "image/webp", request_id
        ).json()
        == asset
    )
    assert (
        upload(client, project["id"], "Mesmo arquivo.webp", data).json()["error"][
            "code"
        ]
        == "ASSET_DUPLICATE"
    )
    assert (
        upload(client, project["id"], "Outro.webp", data, request_id=request_id).json()[
            "error"
        ]["code"]
        == "REQUEST_ID_CONFLICT"
    )
    for filename in (
        "../Aurora.webp",
        "C:\\Aurora.webp",
        "pasta/Aurora.webp",
        "\\\\servidor\\Aurora.webp",
    ):
        assert (
            upload(client, project["id"], filename, data).json()["error"]["code"]
            == "FILENAME_INVALID"
        )
    assert (
        upload(client, project["id"], "Falso.png", data, "image/png").status_code == 415
    )
    assert (
        upload(client, project["id"], "Falso.webp", data, "text/html").status_code
        == 415
    )
    assert upload(client, project["id"], "Truncado.webp", data[:24]).status_code == 415
    assert upload(client, project["id"], "Vazio.png", b"").status_code == 422

    monkeypatch.setattr("app.routes.assets.MAX_UPLOAD_BYTES", 64)
    assert upload(client, project["id"], "Grande.webp", data).status_code == 413
    assert (
        upload(
            client, project["id"], "Grande.webp", iter([data[:32], data[32:]])
        ).status_code
        == 413
    )
    assert list((root / "staging/uploads").iterdir()) == []

    page = client.get(
        "/v1/assets", params={"projectId": project["id"], "kind": "image"}
    ).json()
    assert page["items"] == [asset]
    assert "relativePath" not in asset and str(root) not in first.text
    raw = client.get(asset["previewUrl"], headers={"Range": "bytes=0-15"})
    assert raw.status_code == 206 and raw.content == data[:16]
    assert client.head(asset["thumbnailUrl"]).headers["content-type"] == "image/webp"
    assert (
        client.get(
            asset["thumbnailUrl"], headers={"X-Artifex-Bridge-Token": ""}
        ).status_code
        == 403
    )
    assert (
        root / "projects" / project["id"] / "assets" / asset["id"] / "source.webp"
    ).read_bytes() == data


@pytest.mark.parametrize(
    ("format", "extension", "mime"),
    [("PNG", "png", "image/png"), ("JPEG", "jpg", "image/jpeg")],
)
def test_additional_image_formats_produce_webp_thumbnail(
    workspace, format, extension, mime
):
    client, _ = workspace
    project = create_project(client)
    content = io.BytesIO()
    with Image.open(IMAGE) as picture:
        picture.convert("RGB").save(content, format=format)
    result = upload(
        client, project["id"], f"Quadro.{extension}", content.getvalue(), mime
    )
    assert result.status_code == 201, result.text
    asset = result.json()
    assert asset["mime"] == mime and asset["height"] == 288
    assert client.get(asset["thumbnailUrl"]).content[8:12] == b"WEBP"


def test_audio_and_video_are_probed_and_previewable(workspace, tmp_path):
    client, _ = workspace
    project = create_project(client)
    sound = io.BytesIO()
    with wave.open(sound, "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\0\0" * 2000)
    result = upload(client, project["id"], "Tom.wav", sound.getvalue(), "audio/x-wav")
    assert result.status_code == 201, result.text
    assert (
        result.json()["durationSeconds"] == 0.25 and not result.json()["thumbnailUrl"]
    )
    assert (
        client.get(result.json()["previewUrl"], headers={"Range": "bytes=0-3"}).content
        == b"RIFF"
    )

    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "O teste de mídia requer FFmpeg no PATH"
    wav = tmp_path / "tom.wav"
    wav.write_bytes(sound.getvalue())
    mp3 = tmp_path / "tom.mp3"
    subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(wav),
            "-c:a",
            "libmp3lame",
            str(mp3),
        ],
        check=True,
        timeout=8,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    result = upload(client, project["id"], mp3.name, mp3.read_bytes(), "audio/mpeg")
    assert result.status_code == 201, result.text
    assert result.json()["durationSeconds"] > 0 and not result.json()["thumbnailUrl"]

    video = tmp_path / "video-teste.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=96x64:r=10:d=0.4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(video),
        ],
        check=True,
        timeout=8,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    result = upload(client, project["id"], video.name, video.read_bytes(), "video/mp4")
    assert result.status_code == 201, result.text
    asset = result.json()
    assert asset["width"] == 96 and asset["durationSeconds"] == 0.4
    assert client.get(asset["thumbnailUrl"]).content[8:12] == b"WEBP"


def test_verified_backup_is_repeatable_and_keeps_previous_bytes(workspace):
    client, root = workspace
    project = create_project(client)
    image = IMAGE.read_bytes()
    asset = upload(client, project["id"], "Farol.webp", image).json()
    endpoint = f"/v1/projects/{project['id']}/backups"
    request = new_request(expectedRevision=2)
    response = client.post(endpoint, json=request)
    assert response.status_code == 201, response.text
    receipt = response.json()
    assert client.post(endpoint, json=request).json() == receipt
    manifest = client.get(receipt["manifestUrl"]).json()
    assert (
        manifest["workspace"]["project"]["revision"] == 2
        and len(manifest["history"]) == 2
    )
    info = manifest["files"][0]
    backup = root / "backups" / receipt["backupId"] / info["path"]
    assert (
        hashlib.sha256(backup.read_bytes()).hexdigest()
        == info["sha256"]
        == asset["sha256"]
    )
    original = (
        root / "projects" / project["id"] / "assets" / asset["id"] / "source.webp"
    )
    original.write_bytes(b"dado adulterado para teste")
    rejected = client.post(endpoint, json=new_request(expectedRevision=2))
    assert (
        rejected.status_code == 409
        and rejected.json()["error"]["code"] == "BACKUP_ASSET_MISMATCH"
    )
    assert backup.read_bytes() == image and len(list((root / "backups").iterdir())) == 1


def test_migration_of_artifex_v1_preserves_existing_rows_and_rejects_foreign_db(
    tmp_path,
):
    root = tmp_path / "artifex"
    root.mkdir()
    file = root / "artifex.sqlite"
    identifier = str(uuid4())
    with closing(sqlite3.connect(file)) as conn:
        conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
        _apply_sql(conn, MIGRATIONS[0].read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_migrations VALUES (1, '2026-11-24T10:00:00Z')")
        conn.execute(
            "INSERT INTO projects (id, name, kind, created_at, updated_at) VALUES (?, 'Antigo', 'film', 'x', 'x')",
            (identifier,),
        )
        conn.executemany(
            "INSERT INTO episodes (id, project_id, number, title, created_at) VALUES (?, ?, ?, 'episódio', 'x')",
            [(str(uuid4()), identifier, 5), (str(uuid4()), identifier, 2)],
        )
        conn.commit()
    database = Database(root)
    database.initialize()
    database.initialize()
    with database.transaction() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("SELECT name FROM projects").fetchone()[0] == "Antigo"
        assert [
            tuple(row)
            for row in conn.execute(
                "SELECT number, position FROM episodes ORDER BY position"
            )
        ] == [(2, 0), (5, 1)]

    foreign = tmp_path / "foreign"
    foreign.mkdir()
    foreign_file = foreign / "artifex.sqlite"
    with closing(sqlite3.connect(foreign_file)) as conn:
        conn.execute("CREATE TABLE legacy (name TEXT)")
    before = foreign_file.read_bytes()
    with pytest.raises(RuntimeError, match="não pertence ao ARTIFEX"):
        Database(foreign).initialize()
    assert foreign_file.read_bytes() == before


def test_path_sandbox_and_recovery_of_an_uncommitted_import(workspace, tmp_path):
    client, root = workspace
    project = create_project(client)
    files = Database(root).files
    for path in (
        "../escape",
        "projects/../escape",
        "C:/outside",
        "/outside",
        "projects\\safe",
    ):
        with pytest.raises(WorkspaceError, match="STORAGE_PATH_INVALID"):
            files.path(path)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "test-link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        if os.name == "nt":
            subprocess.run(
                ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(outside)],
                check=True,
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            raise
    with pytest.raises(WorkspaceError, match="STORAGE_PATH_INVALID"):
        files.path("test-link/source.webp")

    orphan = root / "projects" / project["id"] / "assets" / str(uuid4())
    orphan.mkdir(parents=True)
    (orphan / "source.webp").write_bytes(b"bytes de teste de transacao interrompida")
    with TestClient(
        create_app(data_root=root), base_url=ORIGIN, headers=HEADERS
    ) as reopened:
        assert reopened.get("/v1/assets").json()["items"] == []
        assert not orphan.exists()
        recovered = list((root / "recovery/uploads").glob("*/source.webp"))
        assert (
            len(recovered) == 1
            and recovered[0].read_bytes() == b"bytes de teste de transacao interrompida"
        )


def test_project_list_exposes_latest_visual_cover_url(workspace):
    client, _ = workspace
    project = create_project(client, name="Capa do Projeto")
    empty_card = client.get("/v1/projects").json()["items"][0]
    assert empty_card["project"]["id"] == project["id"]
    assert empty_card["coverUrl"] is None

    buf = io.BytesIO()
    Image.new("RGB", (64, 36), (255, 106, 0)).save(buf, format="PNG")
    uploaded = upload(client, project["id"], "capa.png", buf.getvalue(), "image/png")
    assert uploaded.status_code == 201, uploaded.text
    asset = uploaded.json()

    card = client.get("/v1/projects").json()["items"][0]
    assert card["coverUrl"] == f"/v1/assets/{asset['id']}/thumbnail"
    assert client.get(card["coverUrl"]).status_code == 200

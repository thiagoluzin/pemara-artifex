from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from app.persistence.database import Database, utc_now
from app.persistence.project_records import project_records
from app.workspace.files import DataFiles

from . import test_workspace
from .test_workspace import IMAGE, create_project, new_request, upload

workspace = test_workspace.workspace


def _project_with_media(client, name):
    project = create_project(client, name)
    added = upload(client, project["id"], "referência.webp", IMAGE.read_bytes())
    assert added.status_code == 201, added.text
    return project["id"], added.json()


def _revision(client, project):
    return client.get(f"/v1/projects/{project}").json()["project"]["revision"]


def _archive(client, project):
    return client.patch(
        f"/v1/projects/{project}",
        json=new_request(expectedRevision=_revision(client, project), archived=True),
    )


def _delete(client, project, name):
    return client.post(
        f"/v1/projects/{project}/delete",
        json=new_request(expectedRevision=_revision(client, project), confirmName=name),
    )


def test_archive_and_restore_verify_managed_files_and_preserve_other_projects(
    workspace,
):
    client, data = workspace
    project, asset = _project_with_media(client, "Festival")
    other, other_asset = _project_with_media(client, "Projeto vizinho")
    path = f"/v1/projects/{project}"
    backup = client.post(
        path + "/backups", json=new_request(expectedRevision=_revision(client, project))
    ).json()
    database = Database(data)
    with database.transaction() as conn:
        source = (
            data
            / conn.execute(
                "SELECT relative_path FROM assets WHERE id=?", (asset["id"],)
            ).fetchone()[0]
        )
    export = data / "projects" / project / "exports" / "exemplo.mp4"
    export.parent.mkdir()
    export.write_bytes(b"exportacao de teste")

    receipt = _archive(client, project)
    assert receipt.status_code == 200, receipt.text
    assert client.get(path).json()["project"]["archivedOnDisk"]
    assert {
        item["project"]["id"] for item in client.get("/v1/projects").json()["items"]
    } == {other}
    assert not (data / "projects" / project).exists()
    assert not (data / "backups" / backup["backupId"]).exists()
    assert (
        client.get(asset["previewUrl"]).json()["error"]["code"]
        == "PROJECT_MEDIA_ARCHIVED"
    )
    assert client.get(other_asset["previewUrl"]).content == IMAGE.read_bytes()

    package = data.parent / "archive" / f"{project}.zip"
    intact = package.read_bytes()
    with ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifesto.json"))
        records = json.loads(archive.read("catalogo.json"))
        assert records["projects"][0]["id"] == project
        key = "workspace/" + source.relative_to(data).as_posix()
        assert (
            hashlib.sha256(archive.read(key)).hexdigest()
            == manifest["files"][key]["sha256"]
            == asset["sha256"]
        )
        assert (
            f"workspace/backups/{backup['backupId']}/manifest.json" in manifest["files"]
        )
    package.write_bytes(b"pacote danificado")
    rejected = client.patch(
        path,
        json=new_request(expectedRevision=_revision(client, project), archived=False),
    )
    assert (
        rejected.status_code == 409
        and rejected.json()["error"]["code"] == "PROJECT_ARCHIVE_INVALID"
    )
    assert (
        not source.exists()
        and not client.get(path).json()["project"]["storageOperation"]
    )
    package.write_bytes(intact)

    restored = client.patch(
        path,
        json=new_request(expectedRevision=_revision(client, project), archived=False),
    )
    assert restored.status_code == 200, restored.text
    assert not package.exists() and source.read_bytes() == IMAGE.read_bytes()
    assert export.read_bytes() == b"exportacao de teste"
    assert client.get(backup["manifestUrl"]).status_code == 200


def test_delete_only_confirmed_project_including_archive_jobs_and_runtime_data(
    workspace,
):
    client, data = workspace
    project, asset = _project_with_media(client, "Vídeo encerrado")
    other, other_asset = _project_with_media(client, "Outro projeto")
    path = f"/v1/projects/{project}"
    job_id = str(uuid4())
    with Database(data).transaction(write=True) as conn:
        now = utc_now()
        conn.execute(
            """INSERT INTO jobs(id,request_id,project_id,media_type,status,request_json,created_at,updated_at)
                        VALUES (?,?,?,'image','QUEUED','{}',?,?)""",
            (job_id, str(uuid4()), project, now, now),
        )
        conn.execute(
            "INSERT INTO job_events VALUES (?,1,'queued','{}',?)", (job_id, now)
        )
    engine = data.parent / "engine"
    client.app.state.project_storage.archive.volumes["engine"] = DataFiles(engine)
    output = engine / "output" / "artifex" / job_id / "result.png"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"saida do runtime")
    own_music = data / "music" / job_id / "receita.json"
    own_music.parent.mkdir(parents=True)
    own_music.write_text("{}", encoding="utf-8")
    neighbor = engine / "output" / "artifex" / str(uuid4()) / "result.png"
    neighbor.parent.mkdir()
    neighbor.write_bytes(b"outra geracao")
    blocked = _delete(client, project, "Vídeo encerrado")
    assert (
        blocked.status_code == 409
        and blocked.json()["error"]["code"] == "PROJECT_WORK_ACTIVE"
    )
    assert output.exists() and _archive(client, project).status_code == 409
    with Database(data).transaction(write=True) as conn:
        conn.execute("UPDATE jobs SET status='CANCELED' WHERE id=?", (job_id,))

    wrong = _delete(client, project, "Outro projeto")
    assert (
        wrong.status_code == 422
        and wrong.json()["error"]["code"] == "PROJECT_DELETE_NAME_MISMATCH"
    )
    archived = _archive(client, project)
    assert archived.status_code == 200, archived.text
    archive = data.parent / "archive" / f"{project}.zip"
    with ZipFile(archive) as package:
        assert (
            package.read(f"engine/output/artifex/{job_id}/result.png")
            == b"saida do runtime"
        )
        assert package.read(f"workspace/music/{job_id}/receita.json") == b"{}"
    assert not output.exists() and not own_music.exists() and neighbor.exists()
    payload = new_request(
        expectedRevision=_revision(client, project), confirmName="Vídeo encerrado"
    )
    for _ in range(2):
        response = client.post(path + "/delete", json=payload)
        assert response.status_code == 200 and response.json() == {
            "projectId": project,
            "deleted": True,
        }
    assert not archive.exists() and client.get(path).status_code == 404
    assert client.get(asset["previewUrl"]).status_code == 404
    assert client.get(f"/v1/projects/{other}").status_code == 200
    assert client.get(other_asset["previewUrl"]).content == IMAGE.read_bytes()
    with Database(data).transaction() as conn:
        rows = project_records(conn, project)
        assert not any(
            items for table, items in rows.items() if table != "mutation_receipts"
        )
        assert len(rows["mutation_receipts"]) == 1
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()


def test_archive_resumes_cleanup_after_failure_without_new_package(
    workspace, monkeypatch
):
    client, data = workspace
    project, asset = _project_with_media(client, "Arquivo recuperável")
    path = f"/v1/projects/{project}"
    store = client.app.state.project_storage.archive
    remove = store.remove_live

    def locked_file(_roots):
        raise PermissionError("arquivo em uso no Windows")

    monkeypatch.setattr(store, "remove_live", locked_file)
    payload = new_request(expectedRevision=_revision(client, project), archived=True)
    response = client.patch(path, json=payload)
    assert response.status_code == 503
    assert client.get(path).json()["project"]["storageOperation"] == "archive"
    archive = data.parent / "archive" / f"{project}.zip"
    first = hashlib.sha256(archive.read_bytes()).digest()
    assert (data / "projects" / project).is_dir()
    assert client.get(asset["previewUrl"]).status_code == 409
    blocked = client.post(
        path + "/scenes",
        json=new_request(expectedRevision=_revision(client, project), title="Cena"),
    )
    assert (
        blocked.status_code == 409
        and blocked.json()["error"]["code"] == "PROJECT_STORAGE_PENDING"
    )

    monkeypatch.setattr(store, "remove_live", remove)
    response = client.patch(path, json=payload)
    assert response.status_code == 200, response.text
    assert hashlib.sha256(archive.read_bytes()).digest() == first
    assert not (data / "projects" / project).exists()


def test_archive_unavailable_leaves_project_and_active_media(workspace, monkeypatch):
    client, _ = workspace
    project, asset = _project_with_media(client, "Mídia ativa")
    monkeypatch.setattr(
        client.app.state.project_storage.archive, "target", Path("fora-da-raiz")
    )
    rejected = _archive(client, project)
    assert (
        rejected.status_code == 503
        and rejected.json()["error"]["code"] == "PROJECT_ARCHIVE_OFFLINE"
    )
    assert client.get(asset["previewUrl"]).content == IMAGE.read_bytes()
    assert (
        client.get(f"/v1/projects/{project}").json()["project"]["storageOperation"]
        is None
    )


def test_archive_volume_label_derives_configured_drive(workspace, monkeypatch):
    from app.persistence.project_archive import archive_volume_label

    assert archive_volume_label(Path("G:/Projetos_Arquivados/ARTIFEX")) == "G:"
    assert archive_volume_label(Path("D:/Backups/ARTIFEX")) == "D:"

    client, _ = workspace
    project, _ = _project_with_media(client, "Unidade customizada")
    monkeypatch.setattr(
        client.app.state.project_storage.archive, "target", Path("Q:/Inexistente/ARTIFEX")
    )
    if not Path("Q:/").is_dir():
        rejected = _archive(client, project)
        assert rejected.status_code == 503
        body = rejected.json()["error"]
        assert body["code"] == "PROJECT_ARCHIVE_OFFLINE"
        assert "Q:" in body["message"] and "G:" not in body["message"]

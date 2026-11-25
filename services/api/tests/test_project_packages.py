from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.main import create_app
from app.persistence import project_packages


def test_package_restores_project_and_original_media_without_overwriting(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "bridge_token", "package-test")
    origin = f"http://127.0.0.1:{settings.web_port}"
    headers = {"Origin": origin, "X-Artifex-Bridge-Token": settings.bridge_token}
    workspace = create_app(data_root=tmp_path / "source")
    sandbox = create_app(data_root=tmp_path / "restored")
    buffer = BytesIO()
    Image.new("RGB", (64, 64), "#12355b").save(buffer, format="PNG")
    source = buffer.getvalue()
    with TestClient(workspace, base_url=origin, headers=headers) as source_app:
        project = source_app.post(
            "/v1/projects",
            json={
                "requestId": str(uuid4()),
                "name": "Farol portátil",
                "kind": "film",
            },
        ).json()
        key = project["id"]
        incoming = source_app.post(
            "/v1/assets",
            params={
                "projectId": key,
                "filename": "farol.png",
                "requestId": str(uuid4()),
            },
            content=source,
            headers={"Content-Type": "image/png"},
        )
        assert incoming.status_code == 201, incoming.text
        preview = incoming.json()["previewUrl"]
        saved = source_app.get(f"/v1/projects/{key}").json()
        package = source_app.get(f"/v1/projects/{key}/package")
        assert package.status_code == 200, package.text
        assert package.headers["content-type"] == "application/zip"
    with TestClient(sandbox, base_url=origin, headers=headers) as destination:
        uri = "/v1/projects/package/restore"
        mime = {"Content-Type": "application/zip"}
        assert (
            destination.post(uri, content=b"invalid zip", headers=mime).status_code
            == 422
        )
        assert destination.get(f"/v1/projects/{key}").status_code == 404
        assert (
            destination.post(
                uri,
                content=b"large",
                headers={
                    **mime,
                    "Content-Length": str(project_packages.MAX_PACKAGE + 1),
                },
            ).status_code
            == 413
        )
        assert (
            destination.post(
                uri,
                content=b"invalid length",
                headers={
                    **mime,
                    "Content-Length": "9" * 21,
                },
            ).status_code
            == 422
        )
        with monkeypatch.context() as patch:

            def fail_audit(*args):
                raise OSError("falha simulada ao concluir publicação")

            patch.setattr(project_packages, "audit", fail_audit)
            interrupted = destination.post(uri, content=package.content, headers=mime)
            assert interrupted.status_code == 503
            assert interrupted.json()["error"]["code"] == "STORAGE_UNAVAILABLE"
        assert destination.get(f"/v1/projects/{key}").status_code == 404
        assert not list((tmp_path / "restored" / "projects" / key).rglob("*.*"))
        copied = destination.post(uri, content=package.content, headers=mime)
        assert copied.status_code == 201, copied.text
        assert copied.json() == {"projectId": key, "assetCount": 1}
        assert destination.get(f"/v1/projects/{key}").json() == saved
        assert destination.get(preview).content == source
        assert (
            destination.post(uri, content=package.content, headers=mime).status_code
            == 409
        )
    tampered = BytesIO()
    with (
        ZipFile(BytesIO(package.content)) as original,
        ZipFile(tampered, "w") as altered,
    ):
        for name in original.namelist():
            altered.writestr(
                name,
                b"changed" if name.endswith("/source.png") else original.read(name),
            )
    with TestClient(
        create_app(data_root=tmp_path / "corrupt"), base_url=origin, headers=headers
    ) as other:
        assert (
            other.post(uri, content=tampered.getvalue(), headers=mime).status_code
            == 409
        )
        assert other.get(f"/v1/projects/{key}").status_code == 404

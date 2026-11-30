from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import wave
from time import monotonic, sleep
from uuid import uuid4

import pytest
from PIL import Image

from app.generation.registry import EngineRegistry
from app.generation.service import GenerationService
from app.persistence.assets import Assets
from app.persistence.database import Database
from app.timeline.assistant import TimelineAgent
from app.timeline.contracts import TimelineApproval, TimelineProposalInput
from app.timeline.exports import Exports
from app.timeline.render import MediaInput, _command
from app.workspace.errors import WorkspaceError

from .test_generation import serve_artifex
from .test_workspace import (
    change,
    create_project,
    new_request,
    upload,
    workspace as workspace,
)


@pytest.fixture
def media(tmp_path):
    if not (ffmpeg := shutil.which("ffmpeg")) or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg e ffprobe indisponíveis")
    mp4 = tmp_path / "source.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=24:duration=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(mp4),
        ],
        check=True,
        timeout=15,
    )
    png, wav = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (320, 180), "#4478aa").save(png, format="PNG")
    with wave.open(wav, "wb") as stream:
        stream.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        stream.writeframes(b"\0\0" * 96000)
    return [
        ("Abertura.png", png.getvalue(), "image/png"),
        ("Plano.mp4", mp4.read_bytes(), "video/mp4"),
        ("Som.wav", wav.getvalue(), "audio/wav"),
    ]


def add_assets(client, project_id, media):
    assets = []
    for filename, data, mime in media:
        response = upload(client, project_id, filename, data, mime)
        assert response.status_code == 201, response.text
        assets.append(response.json())
    return assets


def timeline_fixture(http, media, *, opening_frames=24):
    project = create_project(http)
    project_id = project["id"]
    path = f"/v1/projects/{project_id}/timeline"
    assets = add_assets(http, project_id, media)
    created = http.post(path, json=new_request(width=320, height=180))
    assert created.status_code == 201, created.text
    state = created.json()
    tracks = {track["kind"]: track["id"] for track in state["tracks"]}
    edit = http.patch(
        path,
        json=new_request(
            expectedRevision=1,
            operations=[
                dict(
                    op="add",
                    trackId=tracks["video"],
                    assetId=assets[0]["id"],
                    startFrame=0,
                    sourceOutFrame=opening_frames,
                ),
                dict(
                    op="add",
                    trackId=tracks["video"],
                    assetId=assets[1]["id"],
                    startFrame=opening_frames,
                    sourceOutFrame=72,
                ),
                dict(
                    op="add",
                    trackId=tracks["music"],
                    assetId=assets[2]["id"],
                    startFrame=0,
                    sourceOutFrame=48,
                ),
            ],
        ),
    )
    assert edit.status_code == 200, edit.text
    return project_id, path, assets, edit.json()


@pytest.mark.parametrize("cut_opening", [False, True], ids=["trim", "fixed_opening"])
def test_timeline_prompt_routes_through_mcp_and_exports_revision(
    tmp_path, monkeypatch, media, cut_opening
):
    database = Database(tmp_path / "data")
    service = GenerationService(database, EngineRegistry(None))
    agent = TimelineAgent(database)
    worker = Exports(database, Assets(database))
    with serve_artifex(database, service, monkeypatch, timeline_agent=agent) as http:
        project_id, path, assets, before = timeline_fixture(
            http, media, opening_frames=48 if cut_opening else 24
        )
        video = next(
            clip for clip in before["clips"] if clip["assetId"] == assets[1]["id"]
        )
        request = new_request(
            conversationId=str(uuid4()),
            module="cinema",
            prompt=(
                "Retire a imagem fixa de abertura."
                if cut_opening
                else "Corte o primeiro segundo deste clipe."
            ),
            timelineEdit=dict(
                projectId=project_id,
                timelineId=before["id"],
                clipId=video["id"],
                expectedRevision=2,
                userApproval=True,
            ),
        )
        blocked = http.post(
            "/v1/internal/artifex-mcp",
            json=dict(
                name="artifex_get_timeline_context",
                arguments=dict(authorizationId=request["requestId"]),
            ),
            headers={"X-Artifex-MCP-Token": service.mcp_token},
        )
        assert (
            blocked.status_code == 403
            and blocked.json()["error"]["code"] == "TIMELINE_APPROVAL_REQUIRED"
        )
        posted = http.post("/v1/codex/turns", json=request)
        assert posted.status_code == 202, posted.text
        deadline = monotonic() + 10
        while monotonic() < deadline:
            view = http.get(
                f"/v1/codex/turns/{request['conversationId']}/{request['requestId']}"
            ).json()
            if view["status"] in ("completed", "failed"):
                break
            sleep(0.07)
        assert (
            view["status"] == "completed" and view["timelineResult"]["revision"] == 3
        ), view
        assert http.post("/v1/codex/turns", json=request).status_code == 202
        assert http.get(path, params={"revision": 2}).json()["timeline"] == before
        current = http.get(path).json()["timeline"]
        assert current["durationFrames"] == 72
        after = next(clip for clip in current["clips"] if clip["id"] == video["id"])
        if cut_opening:
            assert current["openingStill"] is None
            assert after == {**video, "startFrame": 0}
            assert len(current["clips"]) == 2
            assert (
                next(
                    clip
                    for clip in before["clips"]
                    if clip["assetId"] == assets[2]["id"]
                )
                in current["clips"]
            )
            assert http.get(assets[0]["previewUrl"]).content == media[0][1]
        else:
            assert after["sourceInFrame"] == 24
        assert (
            http.patch(
                path,
                json=new_request(
                    expectedRevision=2,
                    operations=[
                        dict(op="remove", clipId=video["id"]),
                    ],
                ),
            ).status_code
            == 409
        )
        assert (
            http.post(f"{path}/exports", json=new_request(revision=3)).status_code
            == 422
        )
        commands = new_request(revision=3, contentKind="animation")
        result = http.post(f"{path}/exports", json=commands)
        assert result.status_code == 202, result.text
        assert (
            http.post(f"{path}/exports", json=commands).json()["id"]
            == result.json()["id"]
        )
        assert worker.tick()
        output = http.get(f"{path}/exports").json()["items"][0]
        assert output["status"] == "COMPLETED", output
        receipt = output["receipt"]
        assert receipt["sourceHashes"] == {
            asset["id"]: asset["sha256"]
            for asset in (assets[1:] if cut_opening else assets)
        }
        assert receipt["frames"] == 72 and receipt["durationSeconds"] == 3
        assert receipt["videoCodec"] == "h264" and receipt["audioCodec"] == "aac"
        data = http.get(output["previewUrl"]).content
        assert hashlib.sha256(data).hexdigest() == receipt["sha256"]
        restored = http.post(
            f"{path}/restore", json=new_request(expectedRevision=3, sourceRevision=2)
        )
        assert (
            restored.status_code == 200 and restored.json()["clips"] == before["clips"]
        )
        assert restored.json()["revision"] == 4
    with serve_artifex(database, service, monkeypatch, timeline_agent=agent) as http:
        recovered = http.get(
            f"/v1/codex/turns/{request['conversationId']}/{request['requestId']}"
        ).json()
        assert recovered["timelineResult"] == view["timelineResult"]
        assert http.post("/v1/codex/turns", json=request).json() == recovered
        assert http.get(path).json()["timeline"]["revision"] == 4


@pytest.mark.parametrize(
    ("source_size", "active_bounds"),
    [
        ((160, 90), (0, 0, 320, 180)),
        ((272, 152), (0, 0, 320, 180)),
        ((120, 90), (40, 0, 280, 180)),
        ((90, 160), (108, 0, 210, 180)),
    ],
)
def test_export_scales_picture_to_canvas(tmp_path, source_size, active_bounds):
    source = tmp_path / "white.png"
    Image.new("RGB", source_size, "white").save(source)
    output = tmp_path / "revision.mp4"
    state = dict(
        width=320,
        height=180,
        durationFrames=1,
        tracks=[dict(id="v", kind="video")],
        clips=[
            dict(
                assetId="a",
                trackId="v",
                startFrame=0,
                sourceInFrame=0,
                sourceOutFrame=1,
                volume=1,
            )
        ],
    )
    args, _ = _command(state, {"a": MediaInput(source, "image/png", False, "")}, output)
    subprocess.run(args, check=True, timeout=15)
    frame = subprocess.check_output(
        [
            args[0],
            "-loglevel",
            "error",
            "-i",
            str(output),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ]
    )
    bounds = (
        Image.frombytes("L", (320, 180), frame)
        .point(lambda x: 255 if x > 128 else 0)
        .getbbox()
    )
    assert bounds == active_bounds


def test_timeline_scope_overlap_and_export_cancel(workspace, media):
    client, root = workspace
    project_id, path, assets, state = timeline_fixture(client, media)
    video_clips = [
        clip
        for clip in state["clips"]
        if clip["assetId"] in {asset["id"] for asset in assets[:2]}
    ]
    selected, other = video_clips
    conflict = client.patch(
        path,
        json=new_request(
            expectedRevision=2,
            operations=[
                dict(op="move", clipId=other["id"], startFrame=0),
            ],
        ),
    )
    assert (
        conflict.status_code == 409
        and conflict.json()["error"]["code"] == "CLIP_OVERLAP"
    )
    agent = TimelineAgent(Database(root))
    request_id = uuid4()
    grant = TimelineApproval(
        projectId=project_id,
        timelineId=state["id"],
        expectedRevision=2,
        clipId=selected["id"],
        userApproval=True,
    )
    agent.prepare(grant)
    agent.activate(request_id, grant)
    out_of_scope = TimelineProposalInput(
        authorizationId=request_id,
        operations=[
            dict(op="trim", clipId=other["id"], sourceInFrame=1, sourceOutFrame=72),
        ],
    )
    with pytest.raises(WorkspaceError, match="TIMELINE_EDIT_OUT_OF_SCOPE"):
        agent.tool("artifex_propose_timeline_edit", out_of_scope)
    agent.close(request_id)
    assert client.get(path).json()["timeline"] == state
    queued = client.post(
        f"{path}/exports", json=new_request(revision=2, contentKind="mixed")
    ).json()
    canceled = client.post(
        f"{path}/exports/{queued['id']}/cancel", json=new_request()
    ).json()
    assert canceled["status"] == "CANCELED"
    assert not Exports(Database(root), Assets(Database(root))).tick()


def test_board_versions_are_hash_bound_and_markers_are_in_range(workspace, media):
    client, _ = workspace
    project = create_project(client)
    identifier = project["id"]
    path = f"/v1/projects/{identifier}"
    assets = add_assets(client, identifier, media[:2])
    current = client.get(path).json()["project"]["revision"]
    scene = change(client, "POST", f"{path}/scenes", current, title="Bancada")
    take = change(
        client,
        "POST",
        f"{path}/scenes/{scene['entityId']}/takes",
        scene["projectRevision"],
        title="Plano",
    )
    suffix = f"{path}/cinema/takes/{take['entityId']}/versions"
    person = client.post(
        f"{path}/cinema/characters",
        json=new_request(
            name="Ceramista",
            appearance="Cabelo curto e avental",
            referenceAssetIds=[assets[0]["id"]],
        ),
    )
    assert person.status_code == 201, person.text
    built = client.post(
        suffix, json=new_request(assetId=assets[1]["id"], style="Editorial")
    )
    assert built.status_code == 201, built.text
    version = built.json()
    assert (
        version["status"] == "PENDING"
        and version["parameters"]["sha256"] == assets[1]["sha256"]
    )
    version_path = f"{suffix}/{version['id']}"
    assert (
        client.post(
            f"{version_path}/review",
            json=new_request(sha256="0" * 64, status="APPROVED"),
        ).status_code
        == 409
    )
    marked = client.post(
        f"{version_path}/markers",
        json=new_request(
            sha256=assets[1]["sha256"], frame=12, note="Queda momentânea de nitidez"
        ),
    )
    assert marked.status_code == 201, marked.text
    assert (
        client.post(
            f"{version_path}/markers",
            json=new_request(
                sha256=assets[1]["sha256"], frame=80, note="Fora do vídeo"
            ),
        ).status_code
        == 422
    )
    reviewed = client.post(
        f"{version_path}/review",
        json=new_request(sha256=assets[1]["sha256"], status="APPROVED"),
    )
    assert reviewed.status_code == 200, reviewed.text
    board = client.get(f"{path}/cinema").json()
    assert board["versions"][0]["status"] == "APPROVED"
    assert board["versions"][0]["markers"][0]["frame"] == 12
    assert board["characters"][0]["referenceAssetIds"] == [assets[0]["id"]]

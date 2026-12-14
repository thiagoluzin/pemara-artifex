import hashlib
import json
import subprocess
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from PIL import Image
from pydantic import ValidationError

from app.assistant.contracts import TurnRequest
from app.generation import quick_video
from app.generation.cinema_loras import PIKA_HASHES
from app.generation.cinema_profile import CinemaRegistry, _reference_bounds
from app.generation.contracts import TextVideoRequest, generation_payload
from app.generation.jobs import Jobs
from app.persistence.assets import Assets
from app.persistence.database import Database
from app.persistence.projects import QUICK_COLLECTION, Projects, ensure_quick_collection
from app.workspace.contracts import ProjectCreate, SceneCreate, ScenePatch
from app.workspace.errors import WorkspaceError
from app.workspace.media import PNG
from .test_sonus import _validate_contract


def test_quick_gallery_stays_out_of_projects(tmp_path):
    db = Database(tmp_path / "gallery")
    db.initialize()
    projects = Projects(db)
    ensure_quick_collection(db)
    ensure_quick_collection(db)
    assert projects.list("", "all", None, 10)["items"] == []
    assert projects.get(QUICK_COLLECTION)["project"]["name"] == "Criações avulsas"


@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
def test_center_zoom_connects_both_endpoints_and_preserves_legacy_requests(orientation):
    turn = TurnRequest.model_validate({
        "requestId": str(uuid4()), "conversationId": str(uuid4()), "module": "cinema",
        "prompt": "Uma paisagem.", "videoGeneration": {
            "projectId": QUICK_COLLECTION, "profileId": quick_video.BASE, "clipMode": "first",
            "referenceAssetIds": [str(uuid4())], "cameraProfile": quick_video.ZOOM,
            "orientation": orientation, "userApproval": True, "contentKind": "animation",
        },
    })
    req = turn.generation_request()
    data = generation_payload(req)
    _validate_contract("generation-request.schema.json", data)
    graph = quick_video.native_graph(data, 11, "shot")
    width, height = quick_video.dimensions(data)
    crop = graph["camera_close"]["inputs"]["crop_region"]
    assert abs(2 * crop["x"] + crop["width"] - width) <= 1
    assert abs(2 * crop["y"] + crop["height"] - height) <= 1
    assert width / crop["width"] == pytest.approx(1.25, abs=.002)
    assert height / crop["height"] == pytest.approx(1.25, abs=.002)
    assert graph["6"]["inputs"]["first_frame"] == ["camera_open", 0]
    assert graph["6"]["inputs"]["last_frame"] == ["camera_close", 0]
    assert graph["camera_close"]["inputs"]["image"] == ["camera_open", 0]
    assert graph["camera_open"]["inputs"]["image"] == ["ref_0", 0]
    for change in ({"profileId": quick_video.PIKA}, {"clipMode": "text", "referenceAssetIds": []}):
        with pytest.raises(ValidationError):
            TextVideoRequest.model_validate(data | change)
    old = generation_payload(req.model_copy(update={"cameraProfile": None}))
    assert "cameraProfile" not in old
    assert "last_frame" not in quick_video.native_graph(old, 11, "shot")["6"]["inputs"]


def test_cinema_accepts_text_without_frames_and_keeps_render_scope():
    request = TurnRequest.model_validate(
        {
            "requestId": str(uuid4()),
            "conversationId": str(uuid4()),
            "module": "cinema",
            "prompt": "Um pequeno barco no mar.",
            "videoGeneration": {
                "projectId": QUICK_COLLECTION,
                "profileId": quick_video.PROFILE,
                "contentKind": "animation",
                "userApproval": True,
            },
        }
    ).generation_request()
    assert isinstance(request, TextVideoRequest)
    assert request.automaticRetakes == 0
    _validate_contract(
        "generation-request.schema.json", request.model_dump(mode="json")
    )
    assert quick_video.GRAPH["6"]["inputs"]["length"] == 124
    assert all(n["class_type"] != "LoadImage" for n in quick_video.GRAPH.values())


def test_saved_zoom_snapshot_is_project_scoped_and_survives_later_scene_edits(tmp_path):
    db = Database(tmp_path)
    db.initialize()
    projects = Projects(db)
    project = projects.create(ProjectCreate(requestId=uuid4(), name="Plano de teste", kind="film"))
    scene = projects.add_scene(project["id"], SceneCreate(requestId=uuid4(), expectedRevision=1, title="Cena"))
    scene_id = scene["entityId"]
    pose = {"azimuthDeg": 0, "elevationDeg": 0, "distanceM": 6, "lensMm": 40, "targetHeightM": 1.15}
    plan = {"schemaVersion": "1.0", "opening": pose, "closing": pose | {"lensMm": 50}}
    projects.patch_child(project["id"], "scenes", scene_id, ScenePatch(
        requestId=uuid4(), expectedRevision=2, cameraPlan=plan,
    ))
    assets = Assets(db)
    anchor_stage = assets.stage(project["id"], "Ancoragem.png", PNG, None)
    Image.new("RGB", (96, 54), "blue").save(anchor_stage.source, "PNG")
    anchor_data = anchor_stage.source.read_bytes()
    anchor = assets.register(project["id"], str(uuid4()), anchor_stage,
                             hashlib.sha256(anchor_data).hexdigest(), len(anchor_data))
    turn = TurnRequest.model_validate({
        "requestId": str(uuid4()), "conversationId": str(uuid4()), "module": "cinema", "prompt": "Paisagem",
        "videoGeneration": {
            "projectId": project["id"], "profileId": quick_video.BASE, "clipMode": "first",
            "referenceAssetIds": [anchor["id"]], "cameraProfile": quick_video.ZOOM,
            "videoTier": "draft", "contentKind": "animation", "userApproval": True,
            "cameraPlanSource": {"sceneId": scene_id, "plan": plan},
        },
    })
    request = turn.generation_request()
    data = generation_payload(request)
    _validate_contract("generation-request.schema.json", data)
    graph = quick_video.native_graph(data, 11, "job")
    legacy = {key: value for key, value in data.items() if key != "cameraPlanSource"}
    assert graph == quick_video.native_graph(legacy, 11, "job")
    for invalid in ({"videoTier": "production"}, {"orientation": "portrait"}, {"contentKind": "mixed"},
                    {"cameraPlanSource": {"sceneId": scene_id, "plan": plan | {"closing": pose}}}):
        with pytest.raises(ValidationError):
            TextVideoRequest.model_validate(data | invalid)
    legacy_turn = turn.model_copy(update={"videoGeneration": turn.videoGeneration.model_copy(
        update={"cameraPlanSource": None},
    )})
    assert legacy_turn.fingerprint_json() == legacy_turn.model_dump_json(
        exclude={"videoGeneration": {"cameraPlanSource"}},
    )
    assert "cameraPlanSource" not in legacy_turn.fingerprint_json()

    selection = {"engineId": "h3_base_native", "profileId": quick_video.BASE}
    jobs = Jobs(db)
    other = projects.create(ProjectCreate(requestId=uuid4(), name="Outro projeto", kind="film"))
    with pytest.raises(WorkspaceError, match="SCENE_NOT_FOUND"):
        jobs.submit(request.model_copy(update={"projectId": UUID(other["id"])}), selection)
    queued = jobs.submit(request, selection)
    projects.patch_child(project["id"], "scenes", scene_id, ScenePatch(
        requestId=uuid4(), expectedRevision=4,
        cameraPlan=plan | {"closing": plan["closing"] | {"azimuthDeg": 1}},
    ))
    assert jobs.submit(request, selection)["jobId"] == queued["jobId"]
    with pytest.raises(WorkspaceError, match="CAMERA_PLAN_CHANGED"):
        jobs.submit(request.model_copy(update={"requestId": uuid4()}), selection)
    video = tmp_path / "fixture.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=1024x576:r=24",
        "-frames:v", "124", "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast", str(video),
    ], check=True, timeout=20)
    jobs.transition(queued["jobId"], {"QUEUED"}, "VERIFYING", "VERIFYING")
    with db.transaction() as conn:
        saved = conn.execute("SELECT * FROM jobs WHERE id=?", (queued["jobId"],)).fetchone()
    assert json.loads(saved["request_json"])["request"]["cameraPlanSource"] == data["cameraPlanSource"]
    worker = SimpleNamespace(assets=assets, jobs=jobs, cinema=SimpleNamespace(
        client=SimpleNamespace(video=lambda *_: video.read_bytes()),
    ))
    quick_video.finish(worker, saved, SimpleNamespace(version="fixture"), {})
    completed = jobs.get(queued["jobId"])
    _validate_contract("job.schema.json", completed)
    receipt = completed["receipt"]
    assert completed["status"] == "COMPLETED"
    assert receipt["sourceAssetIds"] == [anchor["id"]]
    assert receipt["camera"]["savedPlan"] == {**data["cameraPlanSource"], "anchorSha256": anchor["sha256"]}
    assert receipt["camera"]["lastFrameCrop"] == quick_video.zoom_crop(1024, 576)


def test_cinema_limits_references_to_the_runtime_slots_and_checks_the_bound_adapter(monkeypatch):
    template = {
        "prefix": "ref_image_", "min": 0, "max": 2,
        "input": {"required": {"ref_image": ["IMAGE", {}]}},
    }
    ports = {"ref_images": ["COMFY_AUTOGROW_V3", {"template": template}]}
    registry = CinemaRegistry(None)
    monkeypatch.setattr(registry, "_status", lambda *_: ("available", [], _reference_bounds(ports)))
    monkeypatch.setattr(registry, "quick_status", lambda: ("available", []))
    adapter = quick_video.files_for(quick_video.PIKA, "reference")[-1][1]
    records = [{"filename": adapter, "sha256": PIKA_HASHES[adapter]}]
    monkeypatch.setattr(registry.loras, "list", lambda: records)

    choices = {item["profileId"]: item for item in quick_video.choices(registry)}
    assert choices and all((item["frames"], item["fps"]) == (124, 24) for item in choices.values())
    assert choices[quick_video.PIKA]["modes"]["reference"]["referenceCounts"] == [1, 2]
    assert quick_video.manifest(registry, quick_video.PIKA)["capabilities"]["maxReferences"] == 2
    assert choices[quick_video.CHOREO]["modes"]["reference"]["referenceCounts"] == [4]
    assert choices[quick_video.BASE]["cameraProfiles"][quick_video.ZOOM]["available"]
    assert not choices[quick_video.PIKA]["cameraProfiles"]
    assert registry.native_status(quick_video.BASE, "reference", reference_count=2) == ("available", [])
    assert registry.native_status(quick_video.BASE, "reference", reference_count=3) == (
        "incompatible_runtime", ["VIDEO_REFERENCE_COUNT_UNAVAILABLE"],
    )

    registry._native_cache.clear()
    records[0]["sha256"] = "a" * 64
    assert registry.native_mode(quick_video.PIKA, "reference") == (
        "incompatible_runtime", ["PIKA_LORA_HASH_MISMATCH"], (),
    )
    template["prefix"] = "different_slot_"
    assert registry.native_mode(quick_video.BASE, "reference") == (
        "incompatible_runtime", ["VIDEO_REFERENCE_INPUTS_UNVERIFIED"], (),
    )

@pytest.mark.parametrize("profile,mode,count", [
    (quick_video.BASE, "first", 1), (quick_video.BASE, "pair", 2),
    (quick_video.BASE, "reference", 3), (quick_video.PIKA, "reference", 2),
    (quick_video.PIKA, "pair", 2),
])
def test_native_anchors_bind_contract_and_workflow(profile, mode, count):
    ids = [str(uuid4()) for _ in range(count)]
    request = TurnRequest.model_validate({
        "requestId": str(uuid4()), "conversationId": str(uuid4()), "module": "cinema", "prompt": "Teste de âncora",
        "videoGeneration": {"projectId": QUICK_COLLECTION, "profileId": profile, "clipMode": mode,
                            "contentKind": "animation", "userApproval": True, "referenceAssetIds": ids},
    }).generation_request()
    data = request.model_dump(mode="json")
    _validate_contract("generation-request.schema.json", data)
    assert data["intent"] == quick_video.MODE_INTENTS[mode]
    with pytest.raises(ValidationError):
        TextVideoRequest.model_validate({**data, "intent": "text_to_video"})
    graph = quick_video.native_graph(data, 9, "job")
    inputs = graph["8" if profile == quick_video.PIKA else "6"]["inputs"]
    for i in range(count):
        port = f"ref_images.ref_image_{i}" if mode == "reference" else ("first_frame", "last_frame")[i]
        assert inputs[port] == [f"ref_{i}", 0]
        assert graph[f"ref_{i}"]["inputs"]["image"] == f"artifex/job/ref_{i}.png"
    if count > 1:
        with pytest.raises(ValidationError):
            TextVideoRequest.model_validate({**data, "referenceAssetIds": [ids[0]] * count})


@pytest.mark.parametrize("profile", sorted(quick_video.RETIRED_PROFILES))
def test_removed_video_profiles_fail_before_building_or_replacing_engine(profile):
    from app.workspace.errors import WorkspaceError
    with pytest.raises(WorkspaceError) as caught:
        quick_video.native_graph({"profileId": profile, "clipMode": "reference"}, 0, "retired")
    assert caught.value.code == "MODEL_REMOVED_BY_OWNER"
    registry = CinemaRegistry(None)
    assert registry.native_mode(profile, "reference") == ("removed", ["MODEL_REMOVED_BY_OWNER"], ())
    assert profile not in quick_video.ACTIVE_VARIANTS
    assert profile not in [p["id"] for p in quick_video.descriptions()]


def test_retained_video_quality_defaults_and_historical_contract_validation():
    from pathlib import Path
    from app.generation import cinema_profile

    gen_dir = Path(quick_video.__file__).resolve().parent
    for workflow_name, save_node in (("quick_h3.json", "20"), ("pika_native.json", "17"), ("h3_fl2va.json", "20")):
        wf = json.loads((gen_dir / workflow_name).read_text("utf-8"))
        save_inputs = wf[save_node]["inputs"]
        assert save_inputs["format.codec.encoding"] == "re-encode"
        assert save_inputs["format.codec.encoding.crf"] == 16.0
    assert "format.codec.encoding" not in cinema_profile.GRAPH["20"]["inputs"] or cinema_profile.GRAPH["20"]["inputs"]["format.codec.encoding.crf"] == 16.0

    for tier, expected_enabled in (("draft", False), ("production", False), ("hero", False), ("master", True)):
        g = quick_video.native_graph(
            {"profileId": quick_video.BASE, "clipMode": "text", "videoTier": tier, "prompt": "Teste.", "contentKind": "live_action"},
            12, "job-tier",
        )
        assert g["pemara_h3_spectrum_pemara_spectrum_guard_17"]["inputs"]["enabled"] is expected_enabled
        assert g["2"]["inputs"]["shift_video"] == 12.0
        assert g["6"]["inputs"]["prompt"].startswith("Teste.\nPhotorealistic live-action cinematography")

    with pytest.raises(ValidationError):
        TextVideoRequest.model_validate({
            "projectId": QUICK_COLLECTION, "requestId": str(uuid4()),
            "profileId": quick_video.SINGULARITY, "clipMode": "text",
            "contentKind": "live_action", "prompt": "Sem ref",
        })

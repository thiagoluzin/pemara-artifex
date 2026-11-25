from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.assistant.contracts import TurnRequest
from app.generation import quick_video
from app.generation.cinema_loras import PIKA_HASHES, WILLIAN_OMNI_LORA, WILLIAN_OMNI_SHA256, binding
from app.generation.cinema_profile import CinemaRegistry, _reference_bounds
from app.generation.contracts import TextVideoRequest, generation_payload
from app.persistence.database import Database
from app.persistence.projects import QUICK_COLLECTION, Projects, ensure_quick_collection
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
    assert choices[quick_video.PIKA]["modes"]["reference"]["referenceCounts"] == [1, 2]
    assert quick_video.manifest(registry, quick_video.PIKA)["capabilities"]["maxReferences"] == 2
    assert choices[quick_video.CHOREO]["modes"]["reference"]["referenceCounts"] == [4]
    assert choices[quick_video.BASE]["cameraProfiles"][quick_video.ZOOM]["available"]
    assert not choices[quick_video.PIKA]["cameraProfiles"]
    assert registry.native_status(quick_video.OMNI, "reference", reference_count=2) == ("available", [])
    assert registry.native_status(quick_video.OMNI, "reference", reference_count=3) == (
        "incompatible_runtime", ["VIDEO_REFERENCE_COUNT_UNAVAILABLE"],
    )

    registry._native_cache.clear()
    records[0]["sha256"] = "a" * 64
    assert registry.native_mode(quick_video.PIKA, "reference") == (
        "incompatible_runtime", ["PIKA_LORA_HASH_MISMATCH"], (),
    )
    template["prefix"] = "different_slot_"
    assert registry.native_mode(quick_video.OMNI, "reference") == (
        "incompatible_runtime", ["VIDEO_REFERENCE_INPUTS_UNVERIFIED"], (),
    )

@pytest.mark.parametrize("profile,mode,count", [
    (quick_video.BASE, "first", 1), (quick_video.BASE, "pair", 2),
    (quick_video.OMNI, "reference", 3), (quick_video.PIKA, "reference", 2),
    (quick_video.OMNI_WILLIAN, "reference", 2),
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


def test_willian_omni_binds_exact_lora_and_native_audio_without_changing_omni(monkeypatch):
    profile = quick_video.OMNI_WILLIAN
    request = {"profileId": profile, "clipMode": "reference", "referenceAssetIds": ["image"]}
    graph = quick_video.native_graph(request, 0, "check")
    original = quick_video.native_graph({**request, "profileId": quick_video.OMNI}, 0, "check")
    assert graph["willian_lora"]["inputs"] == {
        "model": ["1", 0], "lora_name": WILLIAN_OMNI_LORA, "strength_model": 1.0,
    }
    assert graph["2"]["inputs"] == {"model": ["willian_lora", 0], "shift_video": 12.0, "shift_audio": 3.0}
    assert graph["8"]["inputs"]["steps"] == 8
    assert graph["15"]["inputs"]["audio"] == ["omni_audio", 0]
    assert "willian_lora" not in original and "audio" not in original["15"]["inputs"]

    registry = CinemaRegistry(None)
    monkeypatch.setattr(registry, "_status", lambda *_: ("available", [], (1, 3)))
    record = {"filename": WILLIAN_OMNI_LORA, "sha256": WILLIAN_OMNI_SHA256}
    monkeypatch.setattr(registry.loras, "list", lambda: [record])
    assert binding(record, None) == "other_profile"
    assert registry.native_mode(profile, "reference") == ("available", [], (1, 2, 3))
    registry._native_cache.clear()
    record["sha256"] = "0" * 64
    assert registry.native_mode(profile, "reference") == (
        "incompatible_runtime", ["OMNI_WILLIAN_LORA_HASH_MISMATCH"], (),
    )

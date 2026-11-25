import hashlib
from zipfile import ZipFile

import opentimelineio as otio

from app.generation.cinema_loras import PIKA_HASHES, binding, tensor_family
from .test_timeline import media as media, timeline_fixture
from .test_workspace import change, create_project, new_request, workspace as workspace


def test_otioz_carries_revision_cuts_tracks_gaps_and_media(workspace, media, tmp_path):
    client, _ = workspace
    _, url, assets, original = timeline_fixture(client, media)
    video = next(c for c in original["clips"] if c["assetId"] == assets[1]["id"])
    changed = client.patch(
        url,
        json=new_request(
            expectedRevision=2,
            operations=[
                {
                    "op": "trim",
                    "clipId": video["id"],
                    "sourceInFrame": 8,
                    "sourceOutFrame": 45,
                },
                {"op": "move", "clipId": video["id"], "startFrame": 31},
            ],
        ),
    ).json()
    for state in (original, changed):
        response = client.get(
            url + "/interchange", params={"revision": state["revision"]}
        )
        assert response.status_code == 200, (
            response.text[:100] if not response.is_success else ""
        )
        bundle = tmp_path / "edit.otioz"
        bundle.write_bytes(response.content)
        reopened = otio.adapters.read_from_file(str(bundle))
        assert reopened.metadata["ARTIFEX"]["revision"] == state["revision"]
        assert len(reopened.tracks) == len(state["tracks"]) == 4
        with ZipFile(bundle) as archive:
            for track, spec in zip(reopened.tracks, state["tracks"]):
                assert track.metadata["ARTIFEX"]["id"] == spec["id"]
                expected = [c for c in state["clips"] if c["trackId"] == spec["id"]]
                clips = list(track.find_clips())
                assert len(clips) == len(expected)
                for clip, cut in zip(clips, expected):
                    assert clip.range_in_parent().start_time.value == cut["startFrame"]
                    assert clip.source_range.start_time.value == cut["sourceInFrame"]
                    assert (
                        clip.source_range.end_time_exclusive().value
                        == cut["sourceOutFrame"]
                    )
                    assert clip.source_range.duration.rate == 24
                    ref = clip.media_reference
                    assert (
                        hashlib.sha256(archive.read(ref.target_url)).hexdigest()
                        == ref.metadata["ARTIFEX"]["sha256"]
                    )
    assert client.get(url + "/interchange?revision=999").status_code == 404


def test_scene_wardrobe_is_scoped_and_survives_character_updates(workspace, media):
    client, _ = workspace
    project, timeline_url, assets, _ = timeline_fixture(client, media)
    url = timeline_url.removesuffix("/timeline")
    current = client.get(url).json()["project"]["revision"]
    scene = change(
        client,
        "POST",
        url + "/scenes",
        current,
        title="Oficina",
        direction="Examine o relógio.",
    )["entityId"]
    card = {
        "name": "Lia",
        "appearance": "Cabelo curto",
        "referenceAssetIds": [assets[0]["id"]],
    }
    look = {
        "sceneId": scene,
        "wardrobe": "Jaleco azul",
        "referenceAssetIds": [assets[0]["id"]],
    }
    created = client.post(
        url + "/cinema/characters", json=new_request(**card, sceneLook=look)
    ).json()
    character_url = url + "/cinema/characters/" + created["id"]
    update = new_request(
        **(card | {"appearance": "Cabelo castanho"}), expectedRevision=1
    )
    assert client.patch(character_url, json=update).status_code == 200
    assert client.patch(character_url, json=update).json()["revision"] == 2
    brief = client.get(f"{url}/cinema/scenes/{scene}/characters/{created['id']}").json()
    assert brief == {
        "scene": "Oficina",
        "direction": "Examine o relógio.",
        "name": "Lia",
        "appearance": "Cabelo castanho",
        "wardrobe": "Jaleco azul",
        "referenceAssetIds": look["referenceAssetIds"],
    }
    invalid_scene = create_project(client, "Outro projeto")["id"]
    assert (
        client.get(
            f"/v1/projects/{invalid_scene}/cinema/scenes/{scene}/characters/{created['id']}"
        ).status_code
        == 404
    )
    assert (
        client.patch(
            character_url, json=new_request(**card, expectedRevision=1, sceneLook=look)
        ).status_code
        == 409
    )
    assert (
        client.patch(
            character_url,
            json=new_request(
                **card,
                expectedRevision=2,
                sceneLook=look | {"referenceAssetIds": [assets[1]["id"]]},
            ),
        ).status_code
        == 422
    )


def test_adapter_compatibility_requires_the_right_mode_and_exact_weights():
    filename, digest = next(iter(PIKA_HASHES.items()))
    info = {"filename": filename, "sha256": digest}
    assert binding(info, filename) == "bound"
    assert binding(info, None) == "other_profile"
    assert binding(info | {"sha256": "0" * 64}, filename) == "hash_mismatch"
    family = tensor_family(
        {"diffusion_model.transformer_blocks.2.img_mlp.out.lora_A.weight": {}}
    )
    assert (
        binding({"filename": "renamed.safetensors", "tensorFamily": family}, None)
        == "incompatible"
    )
    assert tensor_family({"a": "b"}) is None

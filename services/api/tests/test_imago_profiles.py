import io
import json
import struct

from PIL import Image

from app.generation.live_preview import preview_data
from app.generation.registry import ENGINE_NAMES, PROFILES, QWEN, SIZES, workflow


def test_all_image_profiles_bind_engine_orientation_and_output():
    assert len(PROFILES) == 16
    for engine in ENGINE_NAMES:
        for tier, size in SIZES.items():
            for ratio in ("16:9", "9:16"):
                (profile,) = [
                    p
                    for p in PROFILES.values()
                    if (p["engineId"], p["tier"], p["aspectRatio"])
                    == (engine, tier, ratio)
                ]
                output = size if ratio == "16:9" else size[::-1]
                graph = workflow("Vaso", 42, "job", profile["id"])
                assert ("qwen_image" in graph["1"]["inputs"]["unet_name"]) == (
                    engine == QWEN
                )
                native = graph["8" if engine == QWEN else "4"]["inputs"]
                assert (native["width"], native["height"]) == (
                    profile["nativeWidth"],
                    profile["nativeHeight"],
                )
                last = graph["7"]["inputs"]["images"][0]
                if last == "9":
                    resize = graph[last]["inputs"]
                    assert resize["upscale_method"] == "lanczos"
                    assert (resize["width"], resize["height"]) == output
                else:
                    assert (native["width"], native["height"]) == output
                assert (profile["width"], profile["height"]) == output


def test_preview_belongs_to_its_prompt_and_sampler():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64)).save(buf, "PNG")
    metadata = json.dumps({"prompt_id": "owned", "node_id": "5"}).encode()
    packet = struct.pack(">II", 4, len(metadata)) + metadata + buf.getvalue()
    assert preview_data(packet, "owned", "5").startswith("data:image/jpeg;base64,")
    assert preview_data(packet, "other", "5") is None
    assert preview_data(packet, "owned", "16") is None
    assert preview_data(packet[:7], "owned", "5") is None

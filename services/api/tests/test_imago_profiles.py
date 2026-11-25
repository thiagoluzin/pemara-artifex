import io
import json
import struct

from PIL import Image

from app.generation.live_preview import preview_data
from app.generation.registry import ENGINE_NAMES, ENGINE_ID, FIX, HIDREAM, PROFILES, QWEN, SIZES, workflow


def test_all_image_profiles_bind_engine_orientation_and_output():
    assert set(ENGINE_NAMES) == {ENGINE_ID, QWEN, FIX, HIDREAM}
    assert len(PROFILES) == len(ENGINE_NAMES) * len(SIZES) * 2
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
                if engine == HIDREAM:
                    assert "hidream" in graph["1"]["inputs"]["ckpt_name"]
                else:
                    assert ("qwen_image" in graph["1"]["inputs"]["unet_name"]) == (engine in (QWEN, FIX))
                if engine == FIX:
                    assert graph["5"]["inputs"]["model"] == ["fix", 0]
                native = graph["4" if engine == ENGINE_ID else "8"]["inputs"]
                assert (native["width"], native["height"]) == (
                    profile["nativeWidth"],
                    profile["nativeHeight"],
                )
                last = graph["7"]["inputs"]["images"][0]
                if graph[last]["class_type"] == "ImageScale":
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

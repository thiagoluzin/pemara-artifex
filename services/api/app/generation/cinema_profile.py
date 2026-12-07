"""Qualified ARTIFEX H3 video profile and its local capability check."""

import hashlib
import json
import shutil
from copy import deepcopy
from pathlib import Path
from threading import Lock
from time import monotonic

from app.persistence.database import utc_now

from .comfy import ComfyClient, ComfyError
from .registry import _options, graph_hash

ENGINE_ID = "minimax_h3_video"
PROFILE_ID = "h3_fl2va_cinema_24_v1"
GUIDED_PROFILE_ID = "h3_ref2va_cinema_24_v1"
WIDTH, HEIGHT, SIZE, FPS, FRAMES = 1088, 608, 832, 24, 124
VRAM_MIN, RAM_MIN = 22 * 1024**3, 55 * 1024**3
GRAPH = json.loads(
    Path(__file__).with_name("h3_fl2va.json").read_text(encoding="utf-8")
)
MODEL_FILES = (
    (
        "diffusion_models",
        "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
        20970379616,
        "UNETLoader",
        "unet_name",
    ),
    (
        "loras",
        "H3-Icy-real-v1_000004200.safetensors",
        155110288,
        "LoraLoaderModelOnly",
        "lora_name",
    ),
    (
        "text_encoders",
        "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        15687142551,
        "CLIPLoader",
        "clip_name",
    ),
    (
        "vae",
        "minimax_h3_video_vae_int8_convrot.safetensors",
        2811065184,
        "VAELoader",
        "vae_name",
    ),
)
GUIDED_MODEL_FILES = (
    (
        "diffusion_models",
        "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
        20970379616,
        "UNETLoader",
        "unet_name",
    ),
    *MODEL_FILES[1:],
)
PROFILE = {
    "id": PROFILE_ID,
    "version": 1,
    "engineId": ENGINE_ID,
    "name": "H3 Vídeo · Câmera fixa",
    "aspectRatio": "16:9",
    "width": WIDTH,
    "height": HEIGHT,
    "fps": FPS,
    "frames": FRAMES,
    "automaticRetakes": 1,
}
SELECTION = {
    "engineId": ENGINE_ID,
    "profileId": PROFILE_ID,
    "selectionReason": "Perfil Cinema para dois quadros do mesmo plano fixo.",
}
GUIDED_PROFILE = {**PROFILE, "id": GUIDED_PROFILE_ID, "name": "H3 Vídeo · Quadro-guia"}
GUIDED_SELECTION = {
    **SELECTION,
    "profileId": GUIDED_PROFILE_ID,
    "selectionReason": "Quadro intermediário autorizado no perfil H3 Ref2VA.",
}


def _guided_graph() -> dict:
    graph = deepcopy(GRAPH)
    graph["1"]["inputs"]["unet_name"] = GUIDED_MODEL_FILES[0][1]
    graph["10"] = {
        "class_type": "MiniMaxH3ReferenceToVideo",
        "inputs": {
            "clip": ["5", 0],
            "vae": ["6", 0],
            "prompt": "",
            "width": SIZE,
            "height": SIZE,
            "length": FRAMES,
            "ref_image_size": "match",
            "ref_images.ref_image_0": ["7", 0],
        },
    }
    graph["guide_image"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "guide.png"},
    }
    positive = ["10", 0]
    for name, image, frame in (
        ("opening", "7", 0),
        ("middle", "guide_image", FRAMES // 2),
        ("ending", "8", FRAMES - 1),
    ):
        node = f"guide_{name}"
        graph[node] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {
                "positive": positive,
                "latent": ["10", 1],
                "vae": ["6", 0],
                "image": [image, 0],
                "frame_idx": frame,
            },
        }
        positive = [node, 0]
    graph["12"]["inputs"]["conditioning"] = positive
    return graph


GUIDED_GRAPH = _guided_graph()


def workflow(
    prompt: str,
    correction: str,
    seed: int,
    job_id: str,
    prompt_id: str,
    *,
    preserve_holds: bool = False,
    guide_frame: int | None = None,
) -> dict:
    graph = deepcopy(GUIDED_GRAPH if guide_frame is not None else GRAPH)
    graph["7"]["inputs"]["image"] = f"artifex/{job_id}/first.png"
    graph["8"]["inputs"]["image"] = f"artifex/{job_id}/last.png"
    pacing = (
        "A fixed-camera shot. Follow the requested timing and preserve intentional pauses."
        if preserve_holds
        else "A fixed-camera shot with one continuous movement. The action starts during the first half-second and leads into an active settling motion."
    )
    direction = (
        f"{pacing} The background keeps the precise colors and brightness of the first reference, including immediately around "
        "the moving silhouette. Match continuity of the subject and wardrobe in both reference frames."
    )
    if guide_frame is not None:
        graph["guide_image"]["inputs"]["image"] = f"artifex/{job_id}/guide.png"
        graph["guide_middle"]["inputs"]["frame_idx"] = guide_frame
        direction += (
            f" The adult in <Picture 1> moves through the intermediate head position at {guide_frame / FPS:.2f} seconds."
            " Carry the motion through one coherent physical pose at a time."
        )
    graph["10"]["inputs"]["prompt"] = "\n".join(
        part for part in (prompt, direction, correction) if part
    )
    graph["14"]["inputs"]["noise_seed"] = seed
    graph["20"]["inputs"]["filename_prefix"] = f"artifex/{prompt_id}/result"
    return graph


def _reference_bounds(inputs: dict) -> tuple[int, int] | None:
    group = inputs.get("ref_images")
    if not isinstance(group, list) or len(group) != 2 or group[0] != "COMFY_AUTOGROW_V3":
        return None
    if not isinstance(group[1], dict):
        return None
    template = group[1].get("template", {})
    minimum, maximum = template.get("min"), template.get("max")
    required = template.get("input", {}).get("required", {})
    if (
        template.get("prefix") != "ref_image_"
        or required.get("ref_image", [])[:1] != ["IMAGE"]
        or type(minimum) is not int
        or type(maximum) is not int
        or not 0 <= minimum <= maximum
    ):
        return None
    return minimum, maximum


class CinemaRegistry:
    def __init__(self, client: ComfyClient | None):
        from .registry import LoraIndex

        self.client = client
        self.loras = LoraIndex(client.root if client else None)
        self._lock = Lock()
        self._cache: dict[bool, tuple[float, dict]] = {}
        self._native_cache = {}
        self._unreachable_until = 0.0
        self._quick_until = 0.0
        self._quick_result = ("unknown", [])

    def check(self, *, guided: bool = False, fresh: bool = False) -> dict:
        with self._lock:
            valid_until, manifest = self._cache.get(guided, (0.0, {}))
            if fresh or monotonic() >= valid_until:
                graph = GUIDED_GRAPH if guided else GRAPH
                files = GUIDED_MODEL_FILES if guided else MODEL_FILES
                status, reasons, _ = self._status(graph, files)
                manifest = {
                    "schemaVersion": "1.0",
                    "id": ENGINE_ID,
                    "displayName": "MiniMax H3 Vídeo local",
                    "mediaTypes": ["video"],
                    "modes": ["first_last_frame"],
                    "status": status,
                    "checkedAt": utc_now(),
                    "reasons": reasons,
                    "modelRefs": [entry[1] for entry in files],
                    "baseFamily": ENGINE_ID,
                    "workflowId": GUIDED_PROFILE_ID if guided else PROFILE_ID,
                    "workflowHash": graph_hash(graph),
                    "license": "MiniMax H3 Community License",
                    "nodeRequirements": sorted(
                        {node["class_type"] for node in graph.values()}
                    ),
                    "capabilities": {
                        "nativeMaxDurationSeconds": FRAMES / FPS,
                        "nativeResolutions": [{"width": SIZE, "height": SIZE}],
                        "aspectRatios": ["1:1"],
                        "maxReferences": 3 if guided else 2,
                        "supportsLora": False,
                        "estimatedVramBytes": VRAM_MIN,
                    },
                }
                self._cache[guided] = (monotonic() + 8, manifest)
            return manifest

    def native_status(self, profile, mode, camera_profile=None, *, reference_count=None):
        status, reasons, counts = self.native_mode(profile, mode, camera_profile)
        if (
            status == "available" and mode == "reference"
            and reference_count is not None and reference_count not in counts
        ):
            return "incompatible_runtime", ["VIDEO_REFERENCE_COUNT_UNAVAILABLE"]
        return status, reasons

    def native_mode(self, profile, mode, camera_profile=None):
        from . import quick_video as video
        if profile in video.RETIRED_PROFILES:
            return "removed", ["MODEL_REMOVED_BY_OWNER"], ()
        if profile == video.PROFILE:
            return (*self.quick_status(), ())
        key = (profile, mode, camera_profile)
        with self._lock:
            until, result = self._native_cache.get(key, (0, None))
            if monotonic() >= until:
                count = {"text": 0, "first": 1, "pair": 2, "reference": 1}[mode]
                if profile == video.CHOREO:
                    count = 4
                graph = video.native_graph({"profileId": profile, "clipMode": mode, "cameraProfile": camera_profile,
                                            "referenceAssetIds": [""] * count}, 0, "check")
                files = video.files_for(profile, mode)
                status, reasons, bounds = self._status(graph, files)
                counts = ()
                if mode == "reference" and status == "available":
                    if bounds is not None:
                        low, high = bounds
                        if profile == video.CHOREO:
                            counts = (4,) if low <= 1 <= high else ()
                        else:
                            limit = 9 if profile in video.ABIRAY_PROFILES else 3
                            counts = tuple(number for number in range(1, limit + 1) if low <= number <= high)
                    if not counts:
                        status, reasons = "incompatible_runtime", ["VIDEO_REFERENCE_INPUTS_UNVERIFIED"]
                if profile in (video.PIKA, video.OMNI_WILLIAN) and status == "available":
                    from .cinema_loras import binding

                    required = files[-1][1]
                    if not any(binding(item, required) == "bound" for item in self.loras.list()):
                        reason = "PIKA_LORA_HASH_MISMATCH" if profile == video.PIKA else "OMNI_WILLIAN_LORA_HASH_MISMATCH"
                        status, reasons, counts = "incompatible_runtime", [reason], ()
                result = (status, reasons, counts)
                self._native_cache[key] = (monotonic()+30, result)
            return result

    def quick_status(self) -> tuple[str, list[str]]:
        from . import quick_video
        with self._lock:
            if monotonic() >= self._quick_until:
                status, reasons, _ = self._status(quick_video.GRAPH, quick_video.FILES)
                self._quick_result = (status, reasons)
                self._quick_until = monotonic() + 8
            return self._quick_result

    def _status(self, graph: dict, model_files: tuple) -> tuple[str, list[str], tuple[int, int] | None]:
        if not self.client:
            return "disabled", ["VIDEO_RUNTIME_NOT_CONFIGURED"], None
        if not all(shutil.which(name) for name in ("ffmpeg", "ffprobe")):
            return "disabled", ["VIDEO_TOOLS_NOT_AVAILABLE"], None
        if monotonic() < self._unreachable_until:
            return "unknown", ["COMFY_UNREACHABLE"], None
        try:
            self.client.runtime()
            nodes = {
                name: self.client.node(name)
                for name in {node["class_type"] for node in graph.values()}
            }
            reference_bounds = None
            for spec in graph.values():
                name = spec["class_type"]
                node = nodes[name]
                inputs = node.get("input", {})
                if (
                    not node
                    or node.get("api_node")
                    or not {key.split(".")[0] for key in spec["inputs"]}.issubset(
                        inputs.get("required", {}) | inputs.get("optional", {})
                    )
                ):
                    return "missing_nodes", [name], None
                if name == "MiniMaxH3ReferenceToVideo":
                    reference_bounds = _reference_bounds(inputs.get("required", {}) | inputs.get("optional", {}))
            missing = []
            for folder, weight, size, node, parameter in model_files:
                model = self.client.root / "models" / folder / weight
                if (
                    not model.is_file()
                    or model.stat().st_size != size
                    or weight not in _options(nodes[node], parameter)
                ):
                    missing.append(weight)
            if missing:
                return "missing_model", missing, None
            if (
                "minimax" not in _options(nodes["CLIPLoader"], "type")
                or ("lcm" if "ManualSigmas" in nodes else "res_multistep")
                not in _options(nodes["KSamplerSelect"], "sampler_name")
                or ("BasicScheduler" in nodes and "simple" not in _options(nodes["BasicScheduler"], "scheduler"))
            ):
                return "incompatible_runtime", ["COMFY_WORKFLOW_OPTIONS_CHANGED"], None
            return "available", [], reference_bounds
        except ComfyError as exc:
            if exc.code == "COMFY_UNREACHABLE":
                self._unreachable_until = monotonic() + 4
            return (
                "incompatible_runtime"
                if exc.code == "COMFY_RUNTIME_INCOMPATIBLE"
                else "unknown"
            ), [exc.code], None
        except (OSError, TypeError, AttributeError, ValueError, KeyError):
            return "unknown", ["VIDEO_REQUIREMENTS_UNVERIFIED"], None


def verify_source(path: Path, expected: str) -> None:
    with path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
            raise ValueError("A mídia do take diverge do catálogo do ARTIFEX.")

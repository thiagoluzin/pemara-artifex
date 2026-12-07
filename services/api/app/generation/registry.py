from __future__ import annotations

import hashlib
import json
import os
import stat
import threading
from pathlib import Path
from time import monotonic

from app.persistence.database import utc_now
from app.workspace.errors import WorkspaceError

from .owner_retirement import require_allowed, RETIRED_ENGINES
from .comfy import ComfyClient, ComfyError
from .cinema_loras import tensor_family
from .contracts import AutoEngine, ImageConsent

ENGINE_ID = "minimax_h3_image"
PROFILE_ID = "h3_image_2560_v1"
MODEL = "minimax_h3_image_pruned_w4a8.safetensors"
ENCODER = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
VAE = "minimax_h3_image_vae_fp16.safetensors"
MODEL_REVISION = "a70325ac34ca5c0c83df578bb5e02237460c1d8d"
MODEL_FILES = (
    ("diffusion_models", MODEL, 12549794530),
    ("text_encoders", ENCODER, 15687142551),
    ("vae", VAE, 1168505312),
)
MODEL_REFS = [MODEL, ENCODER, VAE]
WIDTH, HEIGHT = 2560, 1440
VRAM_MIN = 28 * 1024**3
RAM_MIN = 32 * 1024**3
# Qwen uses a smaller denoiser and encoder. Budget all three weights plus activation headroom.
QWEN_VRAM_MIN = 22 * 1024**3

QWEN = "qwen_image_21"
QWEN_FILES = (
    ("diffusion_models", "qwen_image_2.1_int8_convrot.safetensors", 7256783064),
    ("text_encoders", "qwen3vl_8b_int8_convrot.safetensors", 9350798360),
    ("vae", "qwen_image_2.1_vae_bf16.safetensors", 675509688),
)
FIX = "qwen_image_21_fix"
HIDREAM = "hidream_o1"
FIX_FILE = ("loras", "qwen2.1-detail-fix-2.0.safetensors", 54800124)
HD_FILE = ("checkpoints", "hidream_o1_image_bf16.safetensors", 16365209824)
ENGINE_FILES = {QWEN: QWEN_FILES, ENGINE_ID: MODEL_FILES, FIX: (*QWEN_FILES, FIX_FILE), HIDREAM: (HD_FILE,)}
REFERENCE_ENGINES = {ENGINE_ID, QWEN}
ENGINE_NAMES = {FIX: "Qwen-Image 2.1 + Fix", HIDREAM: "HiDream-O1 Image",ENGINE_ID: "MiniMax H3 Image", QWEN: "Qwen-Image 2.1"}
SIZES = {
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "2K": (2560, 1440),
    "4K": (3840, 2160),
}


def image_profiles():
    profiles = {}
    for engine, name in ENGINE_NAMES.items():
        if engine == HIDREAM:
            continue
        for tier, size in SIZES.items():
            for ratio in ("16:9", "9:16"):
                horizontal = ratio == "16:9"
                width, height = size if horizontal else size[::-1]
                native = (WIDTH, HEIGHT) if engine == ENGINE_ID else (2048, 1152)
                nw, nh = native if horizontal else native[::-1]
                key = f"{engine}_{tier.lower()}_{'landscape' if horizontal else 'portrait'}_v1"
                if engine == ENGINE_ID and tier == "2K" and horizontal:
                    key = PROFILE_ID
                profiles[key] = dict(
                    version=1,
                    qualityTier="high",
                    supportsLora=False,
                    maxReferences=int(engine in REFERENCE_ENGINES),
                    id=key,
                    engineId=engine,
                    name=f"{name} {width} × {height}",
                    width=width,
                    height=height,
                    aspectRatio=ratio,
                    tier=tier,
                    nativeWidth=nw,
                    nativeHeight=nh,
                    steps=6 if engine == ENGINE_ID else 40,
                    resize="none" if width == nw else "lanczos",
                )
    return profiles


PROFILES = image_profiles()
PROFILE = PROFILES[PROFILE_ID]


def workflow(prompt: str, seed: int, job_id: str, profile_id: str = PROFILE_ID, image_mode: str = "text") -> dict:
    require_allowed(profile=profile_id)
    profile = PROFILES[profile_id]
    if image_mode == "expand" and profile["engineId"] != QWEN:
        raise ValueError("A expansão requer o perfil Qwen qualificado.")
    qwen = profile["engineId"] in (QWEN, FIX)
    files = QWEN_FILES if qwen else MODEL_FILES
    graph = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": files[0][1], "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": files[1][1],
                "type": "qwen_image" if qwen else "minimax",
                "device": "default",
            },
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": files[2][1]}},
        "4": {
            "class_type": "MiniMaxH3ImageConditioning",
            "inputs": {
                "clip": ["2", 0],
                "vae": ["3", 0],
                "prompt": prompt,
                "width": profile["nativeWidth"],
                "height": profile["nativeHeight"],
            },
        },
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["4", 0],
                "latent_image": ["4", 1],
                "seed": seed,
                "steps": profile["steps"],
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "6": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["5", 0], "vae": ["3", 0]},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {
                "images": ["6", 0],
                "filename_prefix": f"artifex/{job_id}/result",
            },
        },
    }

    if qwen:
        graph["4"] = {
            "class_type": "TextEncodeQwenImage21",
            "inputs": {
                "clip": ["2", 0],
                "prompt": prompt,
                "negative_prompt": "",
                "resolution": 0,
                "images": {},
            },
        }
        graph["8"] = {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": profile["nativeWidth"],
                "height": profile["nativeHeight"],
                "batch_size": 1,
            },
        }
        graph["5"]["inputs"].update(negative=["4", 1], latent_image=["8", 0])
    if image_mode != "text":
        prefix = {"avatar": "Recreate the exact same avatar, preserving distinctive features, silhouette, palette and costume. ",
                  "person": "Keep the same person, facial geometry, age, skin tone and distinguishing features. ",
                  "reference": "",
                  "expand": "Outpaint a seamless continuation of the scene into the outer margins. Replace mirrored border details with natural scene extensions. Keep the horizon, perspective, palette and scale. The whole image is a single continuous composition without a frame or outline. ",
                  "mask": "Edit the supplied image region according to the request. Preserve the composition and registration of the reference. "}[image_mode]
        graph["4"]["inputs"]["prompt"] = prefix + prompt
        graph["ref"] = {"class_type": "LoadImage", "inputs": {"image": f"artifex/{job_id}/ref_0.png"}}
        if qwen:
            graph["ref_scale"] = {"class_type": "ImageScale", "inputs": {"image": ["ref", 0],
                "upscale_method": "lanczos", "width": profile["nativeWidth"], "height": profile["nativeHeight"], "crop": "center"}}
            graph["4"]["inputs"].update(vae=["3", 0])
            graph["4"]["inputs"]["images.image_1"] = ["ref_scale", 0]
            graph["5"]["inputs"]["latent_image"] = ["4", 2]
            del graph["8"]
            if image_mode == "expand":
                graph["source_latent"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["ref_scale", 0], "vae": ["3", 0]}}
                graph["border_latent"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["source_latent", 0], "mask": ["ref", 1]}}
                graph["5"]["inputs"]["latent_image"] = ["border_latent", 0]
        else:
            graph["4"]["inputs"]["images.image_1"] = ["ref", 0]
    if profile["engineId"] == FIX:
        graph["fix"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": FIX_FILE[1], "strength_model": 1.0}}
        graph["5"]["inputs"]["model"] = ["fix", 0]
    if profile["engineId"] == HIDREAM:
        graph = json.loads(Path(__file__).with_name("hidream_native.json").read_text("utf-8"))
        graph["2"]["inputs"]["text"] = prompt
        graph["8"]["inputs"].update(width=profile["nativeWidth"], height=profile["nativeHeight"])
        graph["9"]["inputs"]["noise_seed"] = seed
        graph["11"]["inputs"]["filename_prefix"] = f"artifex/{job_id}/result"
    if profile["resize"] != "none" and profile["engineId"] == HIDREAM:
        graph["scale"] = {"class_type":"ImageScale","inputs":{"image":["10",0],"width":profile["width"],"height":profile["height"],"upscale_method":"lanczos","crop":"disabled"}}
        graph["11"]["inputs"]["images"] = ["scale",0]
    elif profile["resize"] != "none":
        graph["9"] = {
            "class_type": "ImageScale",
            "inputs": {
                "image": ["6", 0],
                "upscale_method": "lanczos",
                "width": profile["width"],
                "height": profile["height"],
                "crop": "disabled",
            },
        }
        graph["7"]["inputs"]["images"] = ["9", 0]
    if profile["engineId"] == HIDREAM:
        graph["sampler_choice"] = graph.pop("7")
        graph["9"]["inputs"]["sampler"] = ["sampler_choice", 0]
        graph["7"] = graph.pop("11")
    return graph


GRAPH = workflow("", 0, "<jobId>")


def graph_hash(graph: dict) -> str:
    return hashlib.sha256(
        json.dumps(
            graph, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode("ascii")
    ).hexdigest()


def _options(node: dict, name: str) -> list:
    specification = node.get("input", {}).get("required", {}).get(name, [])
    if specification and isinstance(specification[0], list):
        return specification[0]
    if len(specification) > 1 and isinstance(specification[1], dict):
        return specification[1].get("options", [])
    return []


class EngineRegistry:
    def __init__(self, client: ComfyClient | None, engine: str = ENGINE_ID):
        require_allowed(engine=engine)
        self.engine = engine
        self.profiles = [p for p in PROFILES.values() if p["engineId"] == engine]
        self.files = ENGINE_FILES[engine]
        self.base_profile = PROFILE if engine == ENGINE_ID else self.profiles[0]
        self.graph = workflow("", 0, "<jobId>", self.profiles[0]["id"])
        self.client = client
        self._lock = threading.Lock()
        self._cached: dict | None = None
        self._valid_until = 0.0

    def check(self, *, fresh: bool = False) -> dict:
        with self._lock:
            if fresh or self._cached is None or monotonic() >= self._valid_until:
                status, reasons = self._status()
                self._cached = self._manifest(status, reasons)
                self._valid_until = monotonic() + 8
            return self._cached

    def _status(self) -> tuple[str, list[str]]:
        if self.engine in RETIRED_ENGINES:
            return "removed", ["MODEL_REMOVED_BY_OWNER"]
        if self.client is None:
            return "disabled", ["ADAPTERS_NOT_CONFIGURED"]
        try:
            self.client.runtime()
            nodes = {
                node["class_type"]: self.client.node(node["class_type"])
                for node in self.graph.values()
            }
            for graph_node in self.graph.values():
                name = graph_node["class_type"]
                node = nodes[name]
                inputs = node.get("input", {})
                if (
                    not node
                    or node.get("api_node")
                    or not set(graph_node["inputs"]).issubset(
                        inputs.get("required", {}) | inputs.get("optional", {})
                    )
                ):
                    return "missing_nodes", [name]
            if self.engine == HIDREAM:
                model = self.client.root / "models" / HD_FILE[0] / HD_FILE[1]
                if not model.is_file() or model.stat().st_size != HD_FILE[2] or HD_FILE[1] not in _options(nodes["CheckpointLoaderSimple"], "ckpt_name"):
                    return "missing_model", [HD_FILE[1]]
                return "available", []
            if self.engine == FIX and FIX_FILE[1] not in _options(nodes["LoraLoaderModelOnly"], "lora_name"):
                return "missing_model", [FIX_FILE[1]]
            models = (
                ("UNETLoader", "unet_name", self.files[0][1]),
                ("CLIPLoader", "clip_name", self.files[1][1]),
                ("VAELoader", "vae_name", self.files[2][1]),
            )
            missing = [
                name
                for node, argument, name in models
                if name not in _options(nodes[node], argument)
            ]
            for folder, name, size in self.files:
                model = self.client.root / "models" / folder / name
                if not model.is_file() or model.stat().st_size != size:
                    missing.append(name)
            if missing:
                return "missing_model", sorted(set(missing))
            if (
                self.graph["2"]["inputs"]["type"]
                not in _options(nodes["CLIPLoader"], "type")
                or "euler" not in _options(nodes["KSampler"], "sampler_name")
                or "simple" not in _options(nodes["KSampler"], "scheduler")
                or "lanczos" not in _options(nodes["ImageScale"], "upscale_method")
            ):
                return "incompatible_runtime", ["COMFY_WORKFLOW_OPTIONS_CHANGED"]
            return "available", []
        except ComfyError as exc:
            return (
                "incompatible_runtime"
                if exc.code == "COMFY_RUNTIME_INCOMPATIBLE"
                else "unknown"
            ), [exc.code]
        except (OSError, TypeError, AttributeError, ValueError, KeyError):
            return "unknown", ["COMFY_REQUIREMENTS_UNVERIFIED"]

    def _reference_ready(self) -> bool:
        if self.engine not in REFERENCE_ENGINES or not self.client:
            return False
        try:
            encoder = self.client.node(self.graph["4"]["class_type"]).get("input", {})
            ports = encoder.get("required", {}) | encoder.get("optional", {})
            loader = self.client.node("LoadImage")
            return bool(not loader.get("api_node") and "image" in loader.get("input", {}).get("required", {})
                        and "vae" in ports and "images" in ports)
        except (ComfyError, KeyError, TypeError, ValueError, OSError, AttributeError):
            return False

    def _expansion_ready(self) -> bool:
        if self.engine != QWEN or not self.client:
            return False
        try:
            for name, inputs in (("VAEEncode", {"pixels", "vae"}), ("SetLatentNoiseMask", {"samples", "mask"})):
                node = self.client.node(name)
                if node.get("api_node") or not inputs.issubset(node.get("input", {}).get("required", {})):
                    return False
            return True
        except (ComfyError, KeyError, TypeError, ValueError, OSError, AttributeError):
            return False

    def _manifest(self, status: str, reasons: list[str]) -> dict:
        reference_ready = status == "available" and self._reference_ready()
        return {
            "schemaVersion": "1.0",
            "id": self.engine,
            "displayName": ENGINE_NAMES[self.engine],
            "mediaTypes": ["image"],
            "modes": ["text_to_image", "image_edit"] if reference_ready else ["text_to_image"],
            "status": status,
            "checkedAt": utc_now(),
            "reasons": reasons,
            "modelRefs": [item[1] for item in self.files],
            "baseFamily": self.engine,
            "workflowId": self.base_profile["id"],
            "workflowHash": graph_hash(
                workflow("", 0, "<jobId>", self.base_profile["id"])
            ),
            "license": "Consulte a licença do Qwen-Image 2.1"
            if self.engine in (QWEN, FIX)
            else "Consulte a licença do HiDream-O1" if self.engine == HIDREAM else "MiniMax H3 Image Community License",
            "nodeRequirements": [node["class_type"] for node in self.graph.values()],
            "capabilities": {
                "nativeMaxDurationSeconds": None,
                "nativeResolutions": [
                    {"width": p["nativeWidth"], "height": p["nativeHeight"]}
                    for p in self.profiles[:2]
                ],
                "aspectRatios": ["16:9", "9:16"],
                "maxReferences": int(reference_ready),
                "supportsExpansion": reference_ready and self._expansion_ready(),
                "supportsLora": False,
                "estimatedVramBytes": QWEN_VRAM_MIN
                if self.engine in (QWEN, FIX)
                else VRAM_MIN,
            },
        }

    def select(self, options: ImageConsent) -> dict:
        require_allowed(profile=options.profileId, engine=getattr(options.engineSelection, "engineId", ""))
        require_allowed(engine=self.engine)
        if (
            options.engineSelection.mode == "manual"
            and options.engineSelection.engineId != self.engine
        ):
            raise WorkspaceError(
                422,
                "ENGINE_NOT_QUALIFIED",
                "Escolha um motor qualificado para texto em imagem.",
            )
        if (
            options.profileId not in PROFILES
            or PROFILES[options.profileId]["engineId"] != self.engine
            or options.aspectRatio != PROFILES[options.profileId]["aspectRatio"]
            or (options.referenceAssetIds and self.engine not in REFERENCE_ENGINES)
        ):
            raise WorkspaceError(
                422,
                "PROFILE_UNSUPPORTED",
                "Confira o motor, a orientação e o perfil de saída.",
            )
        if options.loraSelections:
            raise WorkspaceError(
                422,
                "LORA_NOT_QUALIFIED",
                "O perfil selecionado não tem LoRAs qualificadas.",
            )
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(
                409,
                "ENGINE_UNAVAILABLE",
                "O gerador selecionado está indisponível.",
                reason=manifest["reasons"][0],
            )
        if options.referenceAssetIds and not manifest["capabilities"]["maxReferences"]:
            raise WorkspaceError(409, "ENGINE_UNAVAILABLE", "O motor não dispõe dos nós locais de referência.")
        if options.expansion and not manifest["capabilities"]["supportsExpansion"]:
            raise WorkspaceError(409, "EXPANSION_UNAVAILABLE", "A expansão requer o Qwen e os nós locais de máscara.")
        return {
            "engineId": self.engine,
            "profileId": options.profileId,
            "selectionReason": "Único motor local qualificado para este perfil."
            if isinstance(options.engineSelection, AutoEngine)
            else "Motor selecionado pelo usuário.",
        }


class LoraIndex:
    def __init__(self, root: Path | None):
        self.root = root
        self._cache: dict[Path, tuple[tuple[int, int], dict]] = {}
        self._lock = threading.Lock()

    def list(self) -> list[dict]:
        if not self.root:
            return []
        folder = self.root / "models" / "loras"
        if not folder.is_dir() or folder.resolve() != folder:
            return []
        with self._lock:
            files = sorted(folder.glob("*.safetensors"))[:128]
            items = []
            for path in files:
                try:
                    item = self._read(path)
                    if item:
                        items.append(item)
                except (OSError, ValueError, TypeError, OverflowError):
                    continue
            self._cache = {
                path: self._cache[path] for path in files if path in self._cache
            }
            return items

    def _read(self, path: Path) -> dict | None:
        details = path.lstat()
        if (
            not stat.S_ISREG(details.st_mode)
            or getattr(details, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            return None
        version = (details.st_size, details.st_mtime_ns)
        cached = self._cache.get(path)
        if cached and cached[0] == version:
            return cached[1]
        with path.open("rb") as stream:
            length = int.from_bytes(stream.read(8), "little")
            if not 1 <= length <= min(details.st_size - 8, 1024 * 1024):
                return None
            header = json.loads(stream.read(length))
            metadata = (
                header.get("__metadata__", {}) if isinstance(header, dict) else {}
            )
            if not isinstance(header, dict) or not isinstance(metadata, dict):
                return None
            stream.seek(0)
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
            after = os.fstat(stream.fileno())
        if (after.st_size, after.st_mtime_ns) != version:
            return None
        family = (
            str(
                metadata.get("artifex.base_family")
                or metadata.get("modelspec.architecture")
                or ""
            )[:100]
            or None
        )
        revision = str(metadata.get("artifex.model_revision") or "")[:100] or None
        compatibility = (
            "unknown" if not family or not revision else "unsupported_profile"
        )
        if family and revision and (family != ENGINE_ID or revision != MODEL_REVISION):
            compatibility = "incompatible"
        item = {
            "id": sha,
            "filename": path.name,
            "sha256": sha,
            "baseFamily": family,
            "tensorFamily": tensor_family(header),
            "modelRevision": revision,
            "compatibility": compatibility,
            "license": str(metadata.get("modelspec.license") or "")[:100] or None,
        }
        self._cache[path] = version, item
        return item

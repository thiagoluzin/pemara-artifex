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

from .comfy import ComfyClient, ComfyError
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

PROFILE = {
    "id": PROFILE_ID,
    "version": 1,
    "engineId": ENGINE_ID,
    "name": "H3 Image 2560 × 1440",
    "qualityTier": "high",
    "aspectRatio": "16:9",
    "width": WIDTH,
    "height": HEIGHT,
    "steps": 6,
    "resize": "none",
    "supportsLora": False,
    "maxReferences": 0,
}


def workflow(prompt: str, seed: int, job_id: str) -> dict:
    return {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": MODEL, "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": ENCODER, "type": "minimax", "device": "default"},
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
        "4": {
            "class_type": "MiniMaxH3ImageConditioning",
            "inputs": {
                "clip": ["2", 0],
                "vae": ["3", 0],
                "prompt": prompt,
                "width": WIDTH,
                "height": HEIGHT,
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
                "steps": PROFILE["steps"],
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
    def __init__(self, client: ComfyClient | None):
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
        if self.client is None:
            return "disabled", ["ADAPTERS_NOT_CONFIGURED"]
        try:
            self.client.runtime()
            nodes = {
                node["class_type"]: self.client.node(node["class_type"])
                for node in GRAPH.values()
            }
            for graph_node in GRAPH.values():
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
            models = (
                ("UNETLoader", "unet_name", MODEL),
                ("CLIPLoader", "clip_name", ENCODER),
                ("VAELoader", "vae_name", VAE),
            )
            missing = [
                name
                for node, argument, name in models
                if name not in _options(nodes[node], argument)
            ]
            for folder, name, size in MODEL_FILES:
                model = self.client.root / "models" / folder / name
                if not model.is_file() or model.stat().st_size != size:
                    missing.append(name)
            if missing:
                return "missing_model", sorted(set(missing))
            if (
                "minimax" not in _options(nodes["CLIPLoader"], "type")
                or "euler" not in _options(nodes["KSampler"], "sampler_name")
                or "simple" not in _options(nodes["KSampler"], "scheduler")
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

    @staticmethod
    def _manifest(status: str, reasons: list[str]) -> dict:
        return {
            "schemaVersion": "1.0",
            "id": ENGINE_ID,
            "displayName": "MiniMax H3 Image local",
            "mediaTypes": ["image"],
            "modes": ["text_to_image"],
            "status": status,
            "checkedAt": utc_now(),
            "reasons": reasons,
            "modelRefs": MODEL_REFS,
            "baseFamily": ENGINE_ID,
            "workflowId": PROFILE_ID,
            "workflowHash": graph_hash(GRAPH),
            "license": "MiniMax H3 Image Community License",
            "nodeRequirements": [node["class_type"] for node in GRAPH.values()],
            "capabilities": {
                "nativeMaxDurationSeconds": None,
                "nativeResolutions": [{"width": WIDTH, "height": HEIGHT}],
                "aspectRatios": ["16:9"],
                "maxReferences": 0,
                "supportsLora": False,
                "estimatedVramBytes": VRAM_MIN,
            },
        }

    def select(self, options: ImageConsent) -> dict:
        if (
            options.engineSelection.mode == "manual"
            and options.engineSelection.engineId != ENGINE_ID
        ):
            raise WorkspaceError(
                422,
                "ENGINE_NOT_QUALIFIED",
                "Escolha um motor qualificado para texto em imagem.",
            )
        if (
            options.profileId != PROFILE_ID
            or options.aspectRatio != "16:9"
            or options.referenceAssetIds
        ):
            raise WorkspaceError(
                422,
                "PROFILE_UNSUPPORTED",
                "Este perfil produz uma imagem nativa 2560 × 1440, sem referências.",
            )
        if options.loraSelections:
            raise WorkspaceError(
                422,
                "LORA_NOT_QUALIFIED",
                "O perfil H3 Image atual não tem LoRAs qualificadas.",
            )
        manifest = self.check()
        if manifest["status"] != "available":
            raise WorkspaceError(
                409,
                "ENGINE_UNAVAILABLE",
                "O H3 Image local está indisponível.",
                reason=manifest["reasons"][0],
            )
        return {
            "engineId": ENGINE_ID,
            "profileId": PROFILE_ID,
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
            if not isinstance(metadata, dict):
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
            "modelRevision": revision,
            "compatibility": compatibility,
            "license": str(metadata.get("modelspec.license") or "")[:100] or None,
        }
        self._cache[path] = version, item
        return item

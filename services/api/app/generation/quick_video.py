"""Native text-to-video using the installed FastH3 8-step model."""

import hashlib
import json
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.persistence.assets import asset_view, require_asset
from app.persistence.database import utc_now
from app.timeline.media import probe
from app.workspace.errors import WorkspaceError
from app.workspace.media import MP4

from .cinema_loras import WILLIAN_OMNI_LORA
from .cinema_profile import MODEL_FILES, GUIDED_MODEL_FILES
from .contracts import SAVED_CAMERA_ZOOM
from .registry import graph_hash

PROFILE = "fasth3_text_video_v1"
ENGINE = "fasth3_text_video"
GRAPH = json.loads(Path(__file__).with_name("quick_h3.json").read_text("utf-8"))
MODEL = GRAPH["1"]["inputs"]["unet_name"]
FILES = (
    ("diffusion_models", MODEL, 22128378696, "UNETLoader", "unet_name"),
    *MODEL_FILES[2:],
)
SELECTION = {
    "engineId": ENGINE,
    "profileId": PROFILE,
    "selectionReason": "Cinema avulso por texto, FastH3 local.",
}


DESCRIPTION = {
    "id": PROFILE,
    "engineId": ENGINE,
    "name": "Cinema · FastH3 avulso",
    "width": 1088,
    "height": 608,
    "frames": 124,
    "fps": 24,
    "aspectRatio": "16:9",
    "automaticRetakes": 0,
}


def manifest(registry, profile=PROFILE):
    engine, name, modes = VARIANTS[profile]
    checked = [(mode, *registry.native_mode(profile, mode)) for mode in modes]
    mode, status, reasons, counts = next((row for row in checked if row[1] == "available"), checked[0])
    reference_count = (counts[0] if counts else 4 if profile == CHOREO else 1) if mode == "reference" else 0
    ids = ["example"] * reference_count
    graph = native_graph({"profileId": profile, "clipMode": mode, "referenceAssetIds": ids}, 0, "example")
    files = files_for(profile, mode)
    return {
        "schemaVersion": "1.0",
        "id": engine,
        "displayName": name,
        "mediaTypes": ["video"],
        "modes": [MODE_INTENTS[key] for key in modes],
        "status": status,
        "reasons": reasons,
        "checkedAt": utc_now(),
        "modelRefs": [item[1] for item in files],
        "baseFamily": "minimax_h3_video",
        "workflowId": profile,
        "workflowHash": graph_hash(graph),
        "license": "Consulte a licença dos pesos selecionados.",
        "nodeRequirements": sorted({n["class_type"] for n in graph.values()}),
        "capabilities": {
            "nativeMaxDurationSeconds": 124 / 24,
            "nativeResolutions": [{"width":w,"height":h} for w,h in dict.fromkeys((t[0],t[1]) for t in TIERS.values())],
            "aspectRatios": ["16:9", "9:16"],
            "maxReferences": max((max(counts, default=0) for _, _, _, counts in checked), default=0),
            "supportsLora": False,
            **({"supportsNativeAudio": True} if profile in (OMNI_WILLIAN, SINGULARITY) else {}),
        },
    }


BASE = "h3_base_native_v1"
ZOOM = "center_zoom_125"
CHOREO = "h3_choreography_v1"
OMNI = "h3_omni_native_v1"
OMNI_WILLIAN = "h3_omni_willian_v1"
SINGULARITY = "h3_singularity_v2"
PIKA = "h3_pika_native_v1"
VARIANTS = {
    PROFILE: (ENGINE, "FastH3 8-Step V2", ("text",)),
    BASE: ("h3_base_native", "MiniMax H3 Base", ("text", "first", "pair", "reference")),
    OMNI: ("fasth3_omni", "FastH3-Omni", ("reference",)),
    OMNI_WILLIAN: ("fasth3_omni_willian", "FastH3-Omni · Willian (+ LoRA)", ("reference",)),
    SINGULARITY: ("h3_singularity_v2", "MiniMax H3 Singularity V2 (+ Áudio)", ("reference",)),
    PIKA: ("pika_flex", "Pika Flex", ("text", "first", "pair", "reference")),
    CHOREO: ("h3_choreography", "MiniMax H3 Ref2VA · Coreografia", ("reference",)),
}
MODE_INTENTS = {"text":"text_to_video","first":"image_to_video","pair":"first_last_frame","reference":"reference_to_video"}
ENGINE_IDS = {values[0] for values in VARIANTS.values()}
TIERS = {"draft": (1024, 576, 10), "production": (1088, 608, 14),
         "hero": (1344, 768, 18), "master": (1344, 768, 20)}
PIKA_GRAPH = json.loads(Path(__file__).with_name("pika_native.json").read_text("utf-8"))
AUDIO_VAE = ("vae", "minimax_h3_audio_vae_fp32.safetensors", 605254808, "VAELoader", "vae_name")


def dimensions(request):
    w, h, _ = TIERS[request.get("videoTier", "production")]
    return (h, w) if request.get("orientation") == "portrait" else (w, h)


def zoom_crop(width, height):
    cw, ch = round(width / SAVED_CAMERA_ZOOM), round(height / SAVED_CAMERA_ZOOM)
    return {"x": (width-cw)//2, "y": (height-ch)//2, "width": cw, "height": ch}


def files_for(profile, mode):
    if profile == PROFILE:
        return FILES
    family = "ref2va" if mode == "reference" else "fl2va"
    diffusion = (GUIDED_MODEL_FILES if mode == "reference" else MODEL_FILES)[0]
    if profile in (OMNI, OMNI_WILLIAN):
        diffusion = ("diffusion_models", "fasth3_omniref_8step_pruned_int8_convrot.safetensors",
                     22213723064, "UNETLoader", "unet_name")
    elif profile == SINGULARITY:
        diffusion = ("diffusion_models", "Minimax-h3_Singularity_ref2va_v2_pruned_int8.safetensors",
                     20967647456, "UNETLoader", "unet_name")
    files = (diffusion, *MODEL_FILES[2:])
    if profile == PIKA:
        return (*files, AUDIO_VAE, ("loras", f"pika_h3_flex_{family}_v1_bf16.safetensors", 1956172304, "LoraLoaderModelOnly", "lora_name"))
    if profile == OMNI_WILLIAN:
        return (*files, AUDIO_VAE, ("loras", WILLIAN_OMNI_LORA, 620278400, "LoraLoaderModelOnly", "lora_name"))
    return (*files, AUDIO_VAE) if mode == "reference" else files


def _compose_prompt(request: dict) -> str:
    base = (request.get("prompt") or "").strip()
    if not base:
        return ""
    if "coherent continuous motion" in base.lower():
        return base
    kind = request.get("contentKind")
    if kind == "live_action":
        cues = "Photorealistic live-action cinematography, natural motivated lighting, crisp textures, consistent facial identity and wardrobe, smooth coherent continuous motion at 24fps with no flickering or warping."
    elif kind == "animation":
        cues = "Consistent illustrated animation style, clean stable linework and palette, coherent continuous motion at 24fps with no flickering or ghosting."
    else:
        cues = "Coherent continuous motion at 24fps, stable lighting and subject proportions across every frame with no flickering or warping."
    if request.get("clipMode") in ("first", "pair", "reference"):
        cues += " Preserve the exact subject appearance, lighting, and environment from the reference frame(s)."
    return f"{base}\n{cues}"


def native_graph(request, seed, job_id):
    profile = request["profileId"]
    mode = request.get("clipMode", "text")
    pika = profile == PIKA
    graph = deepcopy(PIKA_GRAPH if pika else GRAPH)
    files = files_for(profile, mode)
    graph["1"]["inputs"]["unet_name"] = files[0][1]
    if pika:
        graph["2"]["inputs"]["lora_name"] = files[-1][1]
    else:
        steps = TIERS[request.get("videoTier", "production")][2] if profile in (BASE, CHOREO) else 8
        graph["8"]["inputs"]["steps"] = steps
        # Disable Spectrum spectral forecasting on short step schedules so distilled/low-step schedules execute 100% real UNet steps.
        graph["pemara_h3_spectrum_pemara_spectrum_guard_17"]["inputs"]["enabled"] = steps >= 20
        if profile != PROFILE:
            graph["2"]["inputs"]["shift_video"] = 12.0
    cond = graph["8" if pika else "6"]
    args = cond["inputs"]
    args["width"], args["height"] = dimensions(request)
    args["prompt"] = _compose_prompt(request)
    if mode == "reference":
        cond["class_type"] = "MiniMaxH3ReferenceToVideo"
        if not pika:
            graph["audio_vae"] = {"class_type":"VAELoader", "inputs":{"vae_name":AUDIO_VAE[1]}}
        args.update(audio_vae=["7" if pika else "audio_vae", 0], ref_image_size="max" if profile in (OMNI, OMNI_WILLIAN, SINGULARITY) else "match")
    if profile == OMNI_WILLIAN:
        graph["willian_lora"] = {"class_type": "LoraLoaderModelOnly", "inputs": {
            "model": ["1", 0], "lora_name": WILLIAN_OMNI_LORA, "strength_model": 1.0}}
        graph["2"]["inputs"]["model"] = ["willian_lora", 0]
    if profile in (OMNI_WILLIAN, SINGULARITY):
        graph["omni_audio"] = {"class_type": "LTXVAudioVAEDecode", "inputs": {
            "samples": ["12", 1], "audio_vae": ["audio_vae", 0]}}
        graph["15"]["inputs"]["audio"] = ["omni_audio", 0]
    for index, _ in enumerate(request.get("referenceAssetIds", [])):
        key = f"ref_{index}"
        graph[key] = {"class_type":"LoadImage", "inputs":{"image":f"artifex/{job_id}/{key}.png"}}
        port = f"ref_images.ref_image_{index}" if mode == "reference" else ("first_frame", "last_frame")[index]
        if profile != CHOREO or index == 0:
            args[port] = [key, 0]
    if request.get("cameraProfile"):
        if request["cameraProfile"] != ZOOM or profile != BASE or mode != "first":
            raise ValueError("Perfil de câmera incompatível.")
        width, height = dimensions(request)
        graph["camera_open"] = {"class_type": "ImageScale", "inputs": {
            "image": ["ref_0", 0], "width": width, "height": height,
            "upscale_method": "lanczos", "crop": "center"}}
        graph["camera_close"] = {"class_type": "ImageCropV2", "inputs": {
            "image": ["camera_open", 0], "crop_region": zoom_crop(width, height)}}
        args.update(first_frame=["camera_open", 0], last_frame=["camera_close", 0])
        args["prompt"] += "\nOne smooth continuous centered lens zoom in from the opening framing to the closing framing; keep the camera axis steady."
    if profile == CHOREO:
        motion = request.get("motion") or {"contact": 32, "release": 38}
        positive = ["6", 0]
        for i, frame in enumerate((0, motion["contact"], motion["release"], 123)):
            node = f"motion_guide_{i}"
            graph[node] = {"class_type": "MiniMaxH3AddGuide", "inputs": {
                "positive": positive, "latent": ["6", 1], "vae": ["4", 0],
                "image": [f"ref_{i}", 0], "frame_idx": frame}}
            positive = [node, 0]
        graph["7"]["inputs"]["conditioning"] = positive
    graph["12" if pika else "9"]["inputs"]["noise_seed"] = seed
    if pika:
        graph["20"] = graph.pop("17")
    graph["20"]["inputs"]["filename_prefix"] = f"artifex/{job_id}/result"
    return graph


def workflow(job):
    data = json.loads(job["request_json"])
    return native_graph(data["request"], data["seed"], job["id"])


def descriptions():
    return [{**DESCRIPTION, "id": profile, "engineId": engine, "name": name}
            for profile, (engine, name, _) in VARIANTS.items()]


def choices(registry):
    items = []
    for profile, (engine, name, modes) in VARIANTS.items():
        states = {}
        for mode in modes:
            status, reasons, counts = registry.native_mode(profile, mode)
            states[mode] = {"available":status == "available", "reasons":reasons}
            if mode == "reference":
                states[mode]["referenceCounts"] = list(counts)
        camera = {}
        if profile == BASE:
            status, reasons = registry.native_status(BASE, "first", ZOOM)
            camera[ZOOM] = {"available": status == "available", "reasons": reasons, "savedPlan": {
                "videoTier": "draft", "orientation": "landscape",
                "contentKind": "animation", "targetScale": SAVED_CAMERA_ZOOM,
            }}
        items.append({"profileId": profile, "engineId": engine, "name": name, "modes":states, "cameraProfiles":camera,
                      "fixedSteps": None if profile in (BASE, CHOREO) else 6 if profile == PIKA else 8})
    return items


def finish(worker, job, runtime, history):
    ident = job["id"]
    data = json.loads(job["request_json"])
    req = data["request"]
    w, h = dimensions(req)
    files = files_for(req["profileId"], req.get("clipMode", "text"))
    content = worker.cinema.client.video(ident, history)
    stage = worker.assets.stage(
        job["project_id"], "Cinema-" + ident[:8] + ".mp4", MP4, len(content)
    )
    try:
        stage.source.write_bytes(content)
        streams = probe(stage.source)["streams"]
        video = next((s for s in streams if s["codec_type"] == "video"), {})
        if (
            (video.get("width"), video.get("height"), video.get("codec_name"))
            != (w, h, "h264")
            or int(video.get("nb_frames", 0)) != 124
            or Fraction(video.get("avg_frame_rate", "0")) != 24
        ):
            raise ValueError("Vídeo FastH3 fora do perfil solicitado.")
        if req["profileId"] in (OMNI_WILLIAN, SINGULARITY) and not any(
            stream.get("codec_type") == "audio" for stream in streams
        ):
            raise ValueError("O vídeo deste perfil chegou sem o áudio nativo.")
        sha = hashlib.sha256(content).hexdigest()

        def finalize(conn, asset):
            camera = None
            if req.get("cameraProfile"):
                camera = {"profile": ZOOM, "targetScale": SAVED_CAMERA_ZOOM, "lastFrameCrop": zoom_crop(w, h)}
                if source := req.get("cameraPlanSource"):
                    anchor = require_asset(conn, req["referenceAssetIds"][0])
                    camera["savedPlan"] = {**source, "anchorSha256": anchor["sha256"]}
            receipt = {
                "jobId": ident,
                "artifactId": asset["id"],
                "kind": "video",
                "sha256": sha,
                "bytes": len(content),
                "mime": MP4.mime,
                "engineId": job["engine_id"],
                "engineVersion": runtime.version,
                "width": w,
                "height": h,
                "fps": 24,
                "frames": 124,
                "durationSeconds": 124 / 24,
                "workflowId": req["profileId"],
                "workflowHash": graph_hash(workflow(job)),
                "modelIdentifiers": [f[1] for f in files],
                "loraVersions": [f[1] for f in files if f[0] == "loras"],
                "seed": data["seed"],
                "contentKind": data["request"]["contentKind"],
                "sourceAssetIds": req.get("referenceAssetIds", []),
                **({"camera": camera} if camera else {}),
                **({"motion": req["motion"]} if req.get("motion") else {}),
                "createdAt": utc_now(),
                "humanReviewStatus": "PENDING",
                "previewUrl": asset["previewUrl"],
                "thumbnailUrl": asset["thumbnailUrl"],
            }
            if not worker.jobs.complete_registered(conn, ident, receipt):
                raise WorkspaceError(409, "QUICK_CANCELED", "Geração cancelada.")

        try:
            worker.assets.register(
                job["project_id"],
                str(uuid5(NAMESPACE_URL, "artifex:video:" + ident)),
                stage,
                sha,
                len(content),
                job_id=ident,
                finalize=finalize,
            )
        except WorkspaceError as exc:
            if exc.code != "ASSET_DUPLICATE":
                raise
            with worker.database.transaction(write=True) as conn:
                row = require_asset(conn, exc.details["assetId"])
                if row["project_id"] != job["project_id"] or row["sha256"] != sha:
                    raise
                finalize(conn, asset_view(row))
    finally:
        stage.cleanup()

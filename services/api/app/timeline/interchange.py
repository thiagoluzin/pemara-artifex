"""Portable OTIOZ bundles for an immutable ARTIFEX timeline revision."""

import hashlib
import shutil
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile

import opentimelineio as otio
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.workspace.errors import WorkspaceError


def bundle(state, assets):
    staging_parent = assets.files.path("staging/interchange")
    staging_parent.mkdir(parents=True, exist_ok=True)
    required = sum(asset.get("sizeBytes", 0) for asset in state["assets"]) + 64 * 1024
    if shutil.disk_usage(staging_parent).free < required:
        raise WorkspaceError(
            507,
            "STORAGE_SPACE_LOW",
            "Libere espaço na unidade de dados antes de exportar o pacote OTIO.",
        )
    directory = TemporaryDirectory(prefix="artifex-otio-", dir=staging_parent)
    path = Path(directory.name) / "montagem.otioz"
    try:
        with ZipFile(path, "x", allowZip64=True) as archive:
            references = {}
            for asset in state["assets"]:
                source, _ = assets.preview(asset["id"])
                member = f"media/{asset['id']}{source.suffix}"
                digest = hashlib.sha256()
                with (
                    source.open("rb") as src,
                    archive.open(member, "w", force_zip64=True) as dst,
                ):
                    while block := src.read(1024 * 1024):
                        dst.write(block)
                        digest.update(block)
                if digest.hexdigest() != asset["sha256"]:
                    raise WorkspaceError(
                        409,
                        "ASSET_INTEGRITY_MISMATCH",
                        "Uma mídia da montagem diverge do original.",
                    )
                references[asset["id"]] = member
            timeline = to_otio(state, references)
            archive.writestr(
                "content.otio", otio.adapters.write_to_string(timeline, "otio_json")
            )
            archive.writestr("version.txt", "1.0.0")
        return FileResponse(
            path,
            media_type="application/zip",
            filename=f"ARTIFEX-{state['id']}-r{state['revision']}.otioz",
            background=BackgroundTask(directory.cleanup),
        )
    except BaseException:
        directory.cleanup()
        raise


def to_otio(state, references):
    schema = otio.schema
    rate = state["fps"]

    def span(start, duration):
        return otio.opentime.TimeRange(
            otio.opentime.RationalTime(start, rate),
            otio.opentime.RationalTime(duration, rate),
        )

    timeline = schema.Timeline(
        name=f"Montagem · revisão {state['revision']}",
        global_start_time=otio.opentime.RationalTime(0, rate),
    )
    timeline.metadata["ARTIFEX"] = {
        k: state[k] for k in ("id", "projectId", "revision", "width", "height", "fps")
    }
    media = {a["id"]: a for a in state["assets"]}
    for source_track in state["tracks"]:
        kind = (
            schema.TrackKind.Video
            if source_track["kind"] == "video"
            else schema.TrackKind.Audio
        )
        track = schema.Track(name=source_track["name"], kind=kind)
        track.metadata["ARTIFEX"] = {
            "id": source_track["id"],
            "kind": source_track["kind"],
        }
        cursor = 0
        for cut in sorted(
            (c for c in state["clips"] if c["trackId"] == source_track["id"]),
            key=lambda c: c["startFrame"],
        ):
            start = cut["startFrame"]
            if start > cursor:
                track.append(schema.Gap(source_range=span(0, start - cursor)))
            length = cut["sourceOutFrame"] - cut["sourceInFrame"]
            asset = media[cut["assetId"]]
            reference = schema.ExternalReference(target_url=references[asset["id"]])
            reference.metadata["ARTIFEX"] = {
                "assetId": asset["id"],
                "sha256": asset["sha256"],
            }
            clip = schema.Clip(
                name=asset["filename"],
                media_reference=reference,
                source_range=span(cut["sourceInFrame"], length),
            )
            clip.metadata["ARTIFEX"] = {
                k: cut[k] for k in ("id", "volume", "takeVersionId")
            }
            track.append(clip)
            cursor = start + length
        timeline.tracks.append(track)
    return timeline

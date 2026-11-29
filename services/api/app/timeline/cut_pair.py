from pathlib import Path
from tempfile import TemporaryDirectory

from app.persistence.assets import Assets
from app.workspace.errors import WorkspaceError
from app.workspace.media import _run

from . import occlusion
from .contracts import FPS, CutPair, CutPreview
from .media import probe, verified_source
from .render import MediaInput, _command
from .store import (
    end_frame,
    project_asset,
    require_timeline,
    require_timeline_revision,
    snapshot,
)


def analyze_pair(assets: Assets, project_id: str, request: CutPair):
    with assets.database.transaction() as conn:
        timeline = require_timeline(conn, project_id)
        require_timeline_revision(timeline, request.expectedRevision)
        state = snapshot(conn, timeline)
        clips = {clip["id"]: clip for clip in state["clips"]}
        left, right = (
            clips.get(str(key)) for key in (request.leftClipId, request.rightClipId)
        )
        if (
            not left
            or not right
            or left["trackId"] != right["trackId"]
            or end_frame(left) != right["startFrame"]
        ):
            raise WorkspaceError(
                422,
                "CUT_PAIR_INVALID",
                "Escolha dois clipes de vídeo consecutivos e sem intervalo.",
            )
        rows = [
            project_asset(conn, project_id, clip["assetId"]) for clip in (left, right)
        ]
        if any(row["kind"] != "video" for row in rows):
            raise WorkspaceError(
                422, "CUT_VIDEO_REQUIRED", "A análise precisa de dois vídeos."
            )

    paths = {
        row["id"]: verified_source(assets, row)
        for row in {row["id"]: row for row in rows}.values()
    }
    pair = [(clip, paths[clip["assetId"]]) for clip in (left, right)]
    if not isinstance(request, CutPreview):
        return occlusion.suggest(pair)

    out, entry = request.leftOutFrame, request.rightInFrame
    if not (
        max(left["sourceInFrame"] + 1, left["sourceOutFrame"] - occlusion.WINDOW + 1)
        <= out
        <= left["sourceOutFrame"]
        and right["sourceInFrame"]
        <= entry
        < min(right["sourceOutFrame"], right["sourceInFrame"] + occlusion.WINDOW)
    ):
        raise WorkspaceError(
            422,
            "CUT_FRAME_OUTSIDE",
            "Os quadros precisam pertencer às janelas analisadas.",
        )
    first, end = (
        max(left["sourceInFrame"], out - FPS),
        min(right["sourceOutFrame"], entry + FPS),
    )
    scale = min(1, 640 / max(state["width"], state["height"]))
    preview = {
        **state,
        "width": max(2, int(state["width"] * scale / 2) * 2),
        "height": max(2, int(state["height"] * scale / 2) * 2),
        "durationFrames": out - first + end - entry,
        "clips": [
            {**left, "sourceInFrame": first, "sourceOutFrame": out, "startFrame": 0},
            {
                **right,
                "sourceInFrame": entry,
                "sourceOutFrame": end,
                "startFrame": out - first,
            },
        ],
    }
    inputs = {}
    for row in rows:
        if row["id"] not in inputs:
            path = paths[row["id"]]
            audio = any(
                stream["codec_type"] == "audio" for stream in probe(path)["streams"]
            )
            inputs[row["id"]] = MediaInput(path, row["mime"], audio, row["sha256"])
    with TemporaryDirectory(prefix="artifex-cut-preview-") as temporary:
        output = Path(temporary) / "preview.mp4"
        args, _ = _command(preview, inputs, output, seek_near_trim=True)
        _run("ffmpeg", args[1:])
        return output.read_bytes()

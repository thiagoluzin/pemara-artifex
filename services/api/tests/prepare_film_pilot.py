"""Create a portable, isolated 624-second editing fixture; no production writes."""

import argparse
import io
import math
import struct
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app.config import settings
from app.main import create_app
from app.persistence.database import Database
from app.persistence.project_packages import ProjectPackages

from .test_workspace import HEADERS, ORIGIN, TOKEN, create_project, new_request, upload


def main(target):
    labels = ["Amanhecer", "Travessia", "Anoitecer"]
    colors = [(28, 83, 101), (117, 61, 40), (49, 49, 95)]
    settings.bridge_token = TOKEN
    settings.codex_enabled = False
    with TemporaryDirectory() as tmp:
        data = Path(tmp) / "data"
        with TestClient(
            create_app(data_root=data, archive_root=Path(tmp) / "archive"),
            base_url=ORIGIN,
            headers=HEADERS,
        ) as http:
            project = create_project(http, "Travessia · teste de filme com retomada")
            pid = project["id"]
            timeline = f"/v1/projects/{pid}/timeline"
            state = http.post(timeline, json=new_request(width=960, height=540)).json()
            tracks = {t["kind"]: t["id"] for t in state["tracks"]}
            for idx, label in enumerate(labels):
                if idx:
                    state = http.post(
                        timeline + "/restore",
                        json=new_request(
                            expectedRevision=state["revision"], sourceRevision=1
                        ),
                    ).json()
                operations = []
                for clip in range(16):
                    picture = Image.new("RGB", (960, 540), colors[idx])
                    draw = ImageDraw.Draw(picture)
                    draw.ellipse(
                        (
                            480 + 12 * clip,
                            40 + 8 * clip,
                            710 + 12 * clip,
                            270 + 8 * clip,
                        ),
                        fill="#e9b974",
                    )
                    draw.rectangle((0, 375, 960, 540), fill="#17303b")
                    draw.text(
                        (48, 392),
                        label,
                        fill="#ffffff",
                        font=ImageFont.load_default(size=54),
                    )
                    draw.text(
                        (50, 473),
                        f"Plano {clip + 1:02d} / 16",
                        fill="#e9b974",
                        font=ImageFont.load_default(size=25),
                    )
                    png = io.BytesIO()
                    picture.save(png, format="PNG")
                    resp = upload(
                        http,
                        pid,
                        f"seq{idx + 1}-plano{clip + 1:02d}.png",
                        png.getvalue(),
                        "image/png",
                    )
                    resp.raise_for_status()
                    operations.append(
                        dict(
                            op="add",
                            trackId=tracks["video"],
                            assetId=resp.json()["id"],
                            startFrame=clip * 312,
                            sourceOutFrame=312,
                        )
                    )
                wav = io.BytesIO()
                with wave.open(wav, "wb") as sound:
                    sound.setparams((1, 2, 8000, 0, "NONE", "PCM"))
                    second = b"".join(
                        struct.pack(
                            "<h",
                            int(
                                2500
                                * math.sin(2 * math.pi * (240 + idx * 120) * t / 8000)
                            ),
                        )
                        for t in range(8000)
                    )
                    sound.writeframes(second * 208)
                resp = upload(
                    http, pid, f"seq{idx + 1}-som.wav", wav.getvalue(), "audio/wav"
                )
                resp.raise_for_status()
                operations.append(
                    dict(
                        op="add",
                        trackId=tracks["music"],
                        assetId=resp.json()["id"],
                        startFrame=0,
                        sourceOutFrame=4992,
                    )
                )
                edited = http.patch(
                    timeline,
                    json=new_request(
                        expectedRevision=state["revision"], operations=operations
                    ),
                )
                edited.raise_for_status()
                state = edited.json()
                print(
                    label,
                    "revision",
                    state["revision"],
                    "frames",
                    state["durationFrames"],
                    flush=True,
                )
        ProjectPackages(Database(data)).build(pid, target)
        print(pid, target)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("zip", type=Path)
    target = cli.parse_args().zip.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        cli.error("Escolha um arquivo ZIP novo.")
    main(target)

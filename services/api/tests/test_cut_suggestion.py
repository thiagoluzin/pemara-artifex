import os
import subprocess

import numpy as np
import pytest

from app.timeline.media import probe
from app.timeline.occlusion import covers, decode

from .test_workspace import create_project, new_request, upload, workspace as workspace


@pytest.fixture
def shot(tmp_path):
    # The first and last three frames deliberately break the hidden cut.
    # A pale column crosses rightward both while revealing and while covering.
    path = tmp_path / "Coluna.mp4"
    rows, cols = np.indices((64, 96))
    background = np.stack([cols + 20, rows + 60, cols // 2 + 55], axis=-1).astype(
        "uint8"
    )
    source = bytearray()
    for i in range(96):
        frame = background.copy()
        if 3 <= i < 36:
            frame[:, max(0, (i - 8) * 4) :] = 225
        if 54 <= i < 93:
            frame[:, : min(96, (i - 54) * 4)] = 225
        source.extend(frame.tobytes())
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "96x64",
            "-framerate",
            "48",
            "-i",
            "pipe:0",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        input=source,
        check=True,
        timeout=15,
    )
    return path


def two_clips(http, shot):
    project = create_project(http)["id"]
    asset = upload(http, project, shot.name, shot.read_bytes(), "video/mp4").json()
    path = f"/v1/projects/{project}/timeline"
    state = http.post(path, json=new_request(width=320, height=180)).json()
    video = next(t["id"] for t in state["tracks"] if t["kind"] == "video")
    edited = http.patch(
        path,
        json=new_request(
            expectedRevision=1,
            operations=[
                {
                    "op": "add",
                    "trackId": video,
                    "assetId": asset["id"],
                    "startFrame": start,
                    "sourceOutFrame": 48,
                }
                for start in (0, 48)
            ],
        ),
    ).json()
    a, b = edited["clips"]
    return path, new_request(
        expectedRevision=2, leftClipId=a["id"], rightClipId=b["id"]
    )


def test_analyze_preview_and_guard_scope(workspace, shot, tmp_path):
    http, *_ = workspace
    path, pair = two_clips(http, shot)
    before = http.get(path).json()["timeline"]
    result = http.post(path + "/cut-suggestion", json=pair)
    assert result.status_code == 200, result.text
    match = result.json()
    assert match["status"] == "suggested" and match["direction"] == "direita", match
    assert 38 <= match["leftOutFrame"] <= 47
    assert 1 <= match["rightInFrame"] <= 6
    assert match["coveragePercent"] >= 82
    frames = {k: match[k] for k in ("leftOutFrame", "rightInFrame")}
    response = http.post(path + "/cut-preview", json={**pair, **frames})
    assert (
        response.status_code == 200 and response.headers["content-type"] == "video/mp4"
    )
    preview = tmp_path / "preview.mp4"
    preview.write_bytes(response.content)
    streams = probe(preview)["streams"]
    assert {s["codec_type"] for s in streams} == {"video", "audio"}
    assert (
        int(next(s for s in streams if s["codec_type"] == "video")["nb_frames"]) == 48
    )
    assert http.get(path).json()["timeline"] == before
    assert (
        http.post(
            path + "/cut-preview", json={**pair, **frames, "rightInFrame": 48}
        ).status_code
        == 422
    )
    assert (
        http.post(
            path + "/cut-suggestion", json={**pair, "rightClipId": pair["leftClipId"]}
        ).status_code
        == 422
    )
    assert (
        http.post(
            path + "/cut-suggestion", json={**pair, "expectedRevision": 1}
        ).status_code
        == 409
    )
    other, other_pair = two_clips(http, shot)
    assert other != path
    assert (
        http.post(
            path + "/cut-suggestion",
            json={**pair, "leftClipId": other_pair["leftClipId"]},
        ).status_code
        == 422
    )


def test_uniform_fade_and_static_shot_have_no_directional_cover():
    ticks = np.arange(24)
    for levels in (ticks * 10, ticks * 0):
        images = np.broadcast_to(levels[:, None, None, None], (24, 8, 12, 3))
        assert not covers(ticks / 24, images, 0, 24, opening=False)


def test_opposite_direction_is_not_a_match(shot, tmp_path):
    from app.timeline.occlusion import suggest

    opposite = tmp_path / "invertido.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(shot),
            "-vf",
            "hflip",
            "-an",
            "-c:v",
            "libx264",
            str(opposite),
        ],
        check=True,
        timeout=15,
    )
    clip = {"sourceInFrame": 0, "sourceOutFrame": 48}
    assert suggest([(clip, shot), (clip, opposite)]) == {"status": "no_match"}


def test_vfr_trim_retains_original_presentation_times(tmp_path):
    path = tmp_path / "variavel.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=96x64:rate=48:duration=5",
            "-vf",
            "select='if(lt(mod(n,12),6),1,not(mod(n,3)))'",
            "-fps_mode",
            "vfr",
            "-c:v",
            "libx264",
            str(path),
        ],
        check=True,
        timeout=15,
    )
    times, frames = decode(path, 53, 101)
    expected = [n / 48 for n in range(106, 202) if n % 12 < 6 or n % 3 == 0]
    assert len(frames) == len(expected)
    np.testing.assert_allclose(times, expected, atol=1e-6)


@pytest.mark.skipif(
    not os.getenv("ARTIFEX_WORKSPACE_TEST_PORT"), reason="Requer estúdio web de teste"
)
def test_cut_in_browser(shot):
    from playwright.sync_api import expect, sync_playwright

    origin = "http://127.0.0.1:" + os.environ["ARTIFEX_WORKSPACE_TEST_PORT"]
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", args=["--disable-gpu"])
        page = browser.new_page()

        def post(path, **payload):
            res = page.request.post(
                origin + path, data=new_request(**payload), headers=headers
            )
            assert res.ok, res.text()
            return res.json()

        project = post("/v1/projects", name="Ensaio da coluna", kind="film")["id"]
        asset = page.request.post(
            origin + "/v1/assets",
            params={"projectId": project, "filename": shot.name, **new_request()},
            headers={**headers, "Content-Type": "video/mp4"},
            data=shot.read_bytes(),
        ).json()
        path = f"/v1/projects/{project}/timeline"
        state = post(path, width=320, height=180)
        track = next(t["id"] for t in state["tracks"] if t["kind"] == "video")
        res = page.request.patch(
            origin + path,
            headers=headers,
            data=new_request(
                expectedRevision=1,
                operations=[
                    {
                        "op": "add",
                        "trackId": track,
                        "assetId": asset["id"],
                        "startFrame": t,
                        "sourceOutFrame": 48,
                    }
                    for t in (0, 48)
                ],
            ),
        )
        assert res.ok, res.text()
        page.goto(origin + "/#projetos/" + project + "/timeline")
        page.get_by_role("button", name="Modo avançado", exact=True).click()
        panel = page.get_by_role("region", name="Corte por oclusão")
        panel.get_by_role("button", name="Sugerir corte").click()
        video = panel.get_by_label("Prévia da emenda A e B")
        expect(video).to_be_visible()
        marker = page.get_by_role("button", name="Ir para a prévia da emenda")
        marker.click()
        expect(video).to_be_focused()
        video.evaluate("el => el.play()")
        page.wait_for_function(
            "document.querySelector('[aria-label=\"Prévia da emenda A e B\"]').currentTime > 1"
        )
        panel.get_by_label("Primeiro quadro de B").press("ArrowUp")
        panel.get_by_role("button", name="Aplicar em nova revisão").click()
        page.wait_for_function(
            "!document.querySelector('[aria-label=\"Prévia da emenda A e B\"]')"
        )
        after = page.request.get(origin + path).json()["timeline"]
        assert after["revision"] == 3
        a, b = after["clips"]
        assert b["startFrame"] == a["sourceOutFrame"] < 48 and b["sourceInFrame"] > 1
        expect(marker).to_have_count(0)
        browser.close()

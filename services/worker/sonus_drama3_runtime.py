"""Run one Artifex speech job in the installed Fish Drama 3 environment."""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path


def run(source: Path, weights: Path, job: Path) -> None:
    sys.path.insert(0, str(source))
    from fish_drama3 import __version__
    from fish_drama3.web_config import generation_options
    from fish_drama3.web_planning import generation_plan
    from fish_drama3.web_service import Studio

    if __version__ != "0.2.1":
        raise ValueError("Unsupported Drama 3 runtime")

    request = json.loads((job / "request.json").read_text(encoding="utf-8"))
    reference_text = request.get("referenceText", "")
    reference = job / "reference.wav"
    native = job / "native"
    options = generation_options(
        {
            "text": request["prompt"],
            "seed": request["seed"],
            "temperature": request["temperature"],
            "top_p": request["topP"],
            "top_k": 30,
            "max_frames": request["maxFrames"],
            "generation_mode": "single",
            "output_format": "wav",
            "allow_partial": False,
            "reference_text": reference_text,
        },
        False,
    )
    if generation_plan(options)["risk"] == "high":
        raise ValueError("Speech frame budget exceeded")

    os.environ["FISH_DRAMA3_ONESHOT_MEMORY_BOUNDED"] = "1"
    os.environ["FISH_DRAMA3_ONESHOT_CHECKPOINT_PATH"] = str(native / "acoustic-frames.npz")
    for key in ("FISH_DRAMA3_ONESHOT_REFERENCE_AUDIO", "FISH_DRAMA3_ONESHOT_REFERENCE_TEXT"):
        os.environ.pop(key, None)
    if reference_text:
        os.environ["FISH_DRAMA3_ONESHOT_REFERENCE_AUDIO"] = str(reference)
        os.environ["FISH_DRAMA3_ONESHOT_REFERENCE_TEXT"] = reference_text

    studio = Studio(native)
    deadline = time.monotonic() + 540

    def wait_ready() -> dict:
        while time.monotonic() < deadline:
            if (job / "cancel.flag").exists():
                raise InterruptedError
            state = studio.snapshot()
            if state.get("error") or state["status"] == "error":
                raise RuntimeError(str(state.get("error") or state.get("message") or "Drama 3 job failed"))
            if state["status"] == "ready":
                return state
            time.sleep(0.4)
        raise TimeoutError("Drama 3 job exceeded its runtime limit")

    try:
        studio.load(
            {
                "bundle": str(weights / "model"),
                "codec": str(weights / "codec/codec.gguf"),
                "threads": 8,
                "placement_mode": "manual",
                "gpu_expert_layers": 4,
                "headroom_percent": 18,
            }
        )
        wait_ready()
        if reference_text:
            studio.references["artifex-reference"] = reference
            options["reference_id"] = "artifex-reference"
        studio.generate(options)
        result = wait_ready()["result"]
        metrics = result["metrics"]
        if metrics.get("complete") is not True or metrics.get("finish_reason") != "eos":
            raise ValueError("Drama 3 returned incomplete speech")
        shutil.copyfile(studio.exports[result["wav_url"]], job / "speech.wav")
        (job / "result.json").write_text(
            json.dumps({"version": __version__, "finishReason": "eos", "frames": metrics["frames"]}),
            encoding="utf-8",
        )
    finally:
        studio.shutdown()


if __name__ == "__main__":
    try:
        run(*(Path(item).resolve(strict=True) for item in sys.argv[1:]))
    except (InterruptedError, KeyboardInterrupt):
        raise SystemExit(130)
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        raise SystemExit(2)

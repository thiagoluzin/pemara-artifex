"""Run one Artifex Foley/SFX job in the isolated local MMAudio environment."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def run(repo_dir: Path, clip_dir: Path, job_dir: Path) -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["MMAUDIO_CLIP_MODEL"] = f"local-dir:{clip_dir}"

    if (job_dir / "cancel.flag").exists():
        raise InterruptedError

    request = json.loads((job_dir / "request.json").read_text(encoding="utf-8"))
    duration = float(request["durationSeconds"])
    prompt = str(request["prompt"])
    negative_prompt = str(request.get("negativePrompt") or "")
    seed = int(request.get("seed", 42))
    video_name = request.get("video")

    sys.path.insert(0, str(repo_dir))
    os.chdir(repo_dir)

    import torch
    import torchaudio
    from mmaudio.eval_utils import all_model_cfg, generate, load_video
    from mmaudio.model.flow_matching import FlowMatching
    from mmaudio.model.networks import MMAudio, get_my_mmaudio
    from mmaudio.model.utils.features_utils import FeaturesUtils

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU unavailable for MMAudio Foley runtime")

    if (job_dir / "cancel.flag").exists():
        raise InterruptedError

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True

    model_cfg = all_model_cfg["large_44k_v2"]
    model_path = (repo_dir / "weights" / "mmaudio_large_44k_v2.pth").resolve(strict=True)
    vae_path = (repo_dir / "ext_weights" / "v1-44.pth").resolve(strict=True)
    synchformer_ckpt = (repo_dir / "ext_weights" / "synchformer_state_dict.pth").resolve(strict=True)

    device = torch.device("cuda")
    dtype = torch.bfloat16

    with torch.inference_mode():
        net: MMAudio = get_my_mmaudio(model_cfg.model_name).to(device, dtype).eval()
        net.load_weights(torch.load(model_path, map_location=device, weights_only=True))

        feature_utils = FeaturesUtils(
            tod_vae_ckpt=vae_path,
            synchformer_ckpt=synchformer_ckpt,
            enable_conditions=True,
            mode=model_cfg.mode,
            bigvgan_vocoder_ckpt=None,
            need_vae_encoder=False,
        ).to(device, dtype).eval()

        if (job_dir / "cancel.flag").exists():
            raise InterruptedError

        clip_frames = None
        sync_frames = None
        if video_name:
            video_path = (job_dir / str(video_name)).resolve(strict=True)
            video_info = load_video(video_path, duration)
            clip_frames = video_info.clip_frames.unsqueeze(0)
            sync_frames = video_info.sync_frames.unsqueeze(0)
            duration = max(0.5, min(15.0, float(video_info.duration_sec), duration))

        seq_cfg = model_cfg.seq_cfg
        seq_cfg.duration = duration
        net.update_seq_lengths(seq_cfg.latent_seq_len, seq_cfg.clip_seq_len, seq_cfg.sync_seq_len)

        rng = torch.Generator(device=device)
        rng.manual_seed(max(0, seed))
        fm = FlowMatching(min_sigma=0, inference_mode="euler", num_steps=25)

        audios = generate(
            clip_frames,
            sync_frames,
            [prompt],
            negative_text=[negative_prompt],
            feature_utils=feature_utils,
            net=net,
            fm=fm,
            rng=rng,
            cfg_strength=4.5,
        )
        audio = audios.float().cpu()[0]
        if audio.ndim == 1:
            audio = audio.unsqueeze(0)

    if (job_dir / "cancel.flag").exists():
        raise InterruptedError

    raw_wav = job_dir / "raw.wav"
    out_wav = job_dir / "foley.wav"
    torchaudio.save(raw_wav, audio, seq_cfg.sampling_rate)

    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(raw_wav),
            "-ac",
            "2",
            "-ar",
            "44100",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wav_sha = hashlib.sha256(out_wav.read_bytes()).hexdigest()
    (job_dir / "result.json").write_text(
        json.dumps(
            {
                "version": "large_44k_v2",
                "model": model_path.name,
                "durationSeconds": duration,
                "wavSha256": wav_sha,
            }
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    try:
        run(*(Path(item).resolve(strict=True) for item in sys.argv[1:4]))
    except (InterruptedError, KeyboardInterrupt):
        raise SystemExit(130)
    except Exception as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2)

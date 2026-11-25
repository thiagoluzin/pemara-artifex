"""Adapter compatibility for the installed Cinema profiles."""

import re

PIKA_HASHES = {
    "pika_h3_flex_fl2va_v1_bf16.safetensors": "cc5453aeecd6189468409003fe4cf1b57e52ff3a830a0a154b87decbe07358b7",
    "pika_h3_flex_ref2va_v1_bf16.safetensors": "de3745ceb7d8d5c20898dd8fa3a05f1c0b00089ccd55297b2a8bab95c766b0e0",
}


def tensor_family(header):
    # OpenField server/loras.ts (MIT), adapted for MiniMax keys. See notices/openfield.txt.
    patterns = (
        ("minimax_h3", r"blocks[._]\d+[._]attn[._]qkv_proj"),
        ("flux2", r"(double|single)_stream_modulation"),
        ("flux", r"double_blocks[._]\d+[._]"),
        (
            "qwen",
            r"transformer_blocks[._]\d+[._](attn[._]add_[qkv]_proj|img_mlp|txt_mlp|img_mod)",
        ),
        ("ltx", r"transformer_blocks[._]\d+[._](attn1|attn2|audio_attn|ff)[._]"),
        ("wan", r"blocks[._]\d+[._](cross_attn|self_attn)[._]"),
    )
    tensors = [
        key
        for key in header
        if re.search(r"lora[_.](A|B|up|down)(\.\w+)?\.weight$", key)
    ]
    return next(
        (
            family
            for family, pattern in patterns
            if any(re.search(pattern, key) for key in tensors)
        ),
        None,
    )


def binding(item, required):
    name = item["filename"]
    if name in PIKA_HASHES:
        if item["sha256"] != PIKA_HASHES[name]:
            return "hash_mismatch"
        return "bound" if name == required else "other_profile"
    family = item.get("tensorFamily")
    if family and family != "minimax_h3":
        return "incompatible"
    return "unqualified" if family else "unknown"

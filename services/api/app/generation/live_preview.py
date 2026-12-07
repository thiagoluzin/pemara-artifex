"""Progresso do sampler e miniatura vinculados ao prompt desta tentativa."""

from __future__ import annotations

import base64
import io
import json
import struct
from time import monotonic, time

from PIL import Image
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect


def preview_data(packet: bytes, prompt_id: str, node: str) -> str | None:
    if len(packet) < 9 or len(packet) > 2_000_000:
        return None
    event, length = struct.unpack(">II", packet[:8])
    if event != 4 or not 0 < length <= min(250_000, len(packet) - 9):
        return None
    metadata = json.loads(packet[8 : 8 + length])
    if metadata.get("prompt_id") != prompt_id or str(metadata.get("node_id")) != node:
        return None
    with Image.open(io.BytesIO(packet[8 + length :]), formats=["JPEG", "PNG"]) as im:
        if max(im.size) > 2048:
            return None
        im.thumbnail((448, 448))
        buffer = io.BytesIO()
        im.convert("RGB").save(buffer, "JPEG", quality=72)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode(
        "ascii"
    )


class LivePreview:
    def __init__(self):
        self.socket = None
        self.prompt_id = None
        self.next_connect = 0.0

    def close(self):
        if self.socket:
            self.socket.close()
            self.socket = None

    def attach(self, port, prompt_id):
        if self.prompt_id != prompt_id:
            self.close()
            self.prompt_id = prompt_id
            self.next_connect = 0
        if self.socket or monotonic() < self.next_connect:
            return
        self.next_connect = monotonic() + 5
        try:
            self.socket = connect(
                f"ws://127.0.0.1:{port}/ws?clientId={prompt_id}",
                proxy=None,
                open_timeout=1,
                close_timeout=0.2,
                max_size=2_000_000,
            )
            self.socket.send(
                json.dumps(
                    {
                        "type": "feature_flags",
                        "data": {"supports_preview_metadata": True},
                    }
                )
            )
        except (OSError, WebSocketException):
            self.close()

    def read(self, node, timing_file=None):
        steps, image = None, None
        if not self.socket:
            return steps, image
        for _ in range(128):
            try:
                msg = self.socket.recv(timeout=0.004)
                if isinstance(msg, bytes):
                    image = preview_data(msg, self.prompt_id, node) or image
                else:
                    data = json.loads(msg)
                    payload = data.get("data") or {}
                    if (timing_file and payload.get("prompt_id") == self.prompt_id
                            and data.get("type") in {"execution_start", "executing", "execution_cached", "progress", "execution_success", "execution_error"}):
                        event = {key: payload[key] for key in ("node", "value", "max", "timestamp") if key in payload}
                        event.update(event=data["type"], observedAt=time())
                        with timing_file.open("a", encoding="utf-8") as stream:
                            stream.write(json.dumps(event) + "\n")
                    if (
                        data.get("type") == "progress"
                        and payload.get("prompt_id") == self.prompt_id
                        and str(payload.get("node")) == node
                    ):
                        val, total = payload["value"], payload["max"]
                        if (
                            type(val) is int
                            and type(total) is int
                            and 0 <= val <= total <= 10000
                            and total
                        ):
                            steps = (val, total)
            except TimeoutError:
                break
            except WebSocketException:
                self.close()
                break
            except (
                KeyError,
                TypeError,
                ValueError,
                OSError,
                Image.DecompressionBombError,
            ):
                continue
        return steps, image

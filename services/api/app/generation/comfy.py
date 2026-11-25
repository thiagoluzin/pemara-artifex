from __future__ import annotations

import http.client
import json
import re
import socket
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

COMFY_PORT = 8196
RUNTIME_VERSION = "0.45.0"
MAX_JSON = 2 * 1024 * 1024
MAX_IMAGE = 32 * 1024 * 1024
MAX_VIDEO = 64 * 1024 * 1024


class ComfyError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Runtime:
    version: str
    ram_free: int
    vram_free: int
    gpu_index: int


@dataclass(frozen=True)
class QueueEntry:
    prompt_id: str
    running: bool
    owned: bool


class ComfyClient:
    def __init__(self, root: Path, *, port: int = COMFY_PORT):
        if port == 8188 or not 1024 <= port <= 65535:
            raise ValueError("O ARTIFEX exige uma porta ComfyUI dedicada.")
        self.root = root.resolve()
        self.port = port

    def _request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        *,
        maximum: int = MAX_JSON,
    ) -> bytes:
        # O destino e os métodos são definidos pelo adapter. Sem proxy, redirects ou URLs vindas do pedido.
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            data = (
                json.dumps(body, ensure_ascii=True).encode("ascii")
                if body is not None
                else None
            )
            connection.request(
                method,
                path,
                body=data,
                headers={"Content-Type": "application/json"} if data else {},
            )
            response = connection.getresponse()
            if response.status != 200:
                if method == "POST" and path == "/prompt" and response.status == 400:
                    raise ComfyError("COMFY_PROMPT_REJECTED")
                raise ComfyError("COMFY_RESPONSE_INVALID")
            payload = response.read(maximum + 1)
            if len(payload) > maximum:
                raise ComfyError("COMFY_RESPONSE_TOO_LARGE")
            return payload
        except (http.client.HTTPException, socket.timeout, OSError) as exc:
            raise ComfyError("COMFY_UNREACHABLE") from exc
        finally:
            connection.close()

    def _json(self, method: str, path: str, body: dict | None = None) -> dict:
        try:
            data = json.loads(self._request(method, path, body))
            if not isinstance(data, dict):
                raise ValueError
            return data
        except (ValueError, UnicodeError) as exc:
            raise ComfyError("COMFY_RESPONSE_INVALID") from exc

    def runtime(self) -> Runtime:
        info = self._json("GET", "/system_stats")
        try:
            system = info["system"]
            args = system["argv"]
            base = Path(args[args.index("--base-directory") + 1]).resolve()
            if (
                system["comfyui_version"] != RUNTIME_VERSION
                or base != self.root
                or args[args.index("--listen") + 1] != "127.0.0.1"
                or args[args.index("--port") + 1] != str(self.port)
                or "--offline" not in args
                or "--disable-all-custom-nodes" not in args
            ):
                raise ValueError
            device = next(
                entry for entry in info["devices"] if entry.get("type") == "cuda"
            )
            return Runtime(
                RUNTIME_VERSION,
                int(system["ram_free"]),
                int(device["vram_free"]),
                int(device["index"]),
            )
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            StopIteration,
            AttributeError,
        ) as exc:
            raise ComfyError("COMFY_RUNTIME_INCOMPATIBLE") from exc

    def node(self, class_type: str) -> dict:
        return self._json("GET", f"/object_info/{class_type}").get(class_type, {})

    def queue(self) -> list[QueueEntry]:
        response = self._json("GET", "/queue")
        try:
            items = []
            for name in ("queue_running", "queue_pending"):
                if not isinstance(response[name], list):
                    raise ValueError
                for entry in response[name]:
                    prompt_id = entry[1]
                    if not isinstance(prompt_id, str):
                        raise ValueError
                    items.append(
                        QueueEntry(
                            prompt_id,
                            name == "queue_running",
                            own_prompt(entry, prompt_id),
                        )
                    )
            return items
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise ComfyError("COMFY_QUEUE_UNVERIFIED") from exc

    def submit(self, job_id: str, graph: dict) -> None:
        response = self._json(
            "POST",
            "/prompt",
            {
                "prompt_id": job_id,
                "client_id": job_id,
                "prompt": graph,
                "extra_data": {
                    "artifex_job_id": job_id,
                    "preview_method": "latent2rgb",
                },
            },
        )
        if response.get("prompt_id") != job_id or response.get("node_errors"):
            raise ComfyError("COMFY_SUBMISSION_UNCONFIRMED")

    def history(self, job_id: str) -> dict | None:
        history = self._json("GET", f"/history/{job_id}").get(job_id)
        if history is None:
            return None
        if not isinstance(history, dict) or not own_prompt(
            history.get("prompt"), job_id
        ):
            raise ComfyError("COMFY_JOB_OWNERSHIP_UNVERIFIED")
        return history

    def cancel(self, entry: QueueEntry) -> None:
        if not entry.owned:
            raise ComfyError("COMFY_JOB_OWNERSHIP_UNVERIFIED")
        if entry.running:
            self._request("POST", "/interrupt", {"prompt_id": entry.prompt_id})
        else:
            self._request("POST", "/queue", {"delete": [entry.prompt_id]})

    def image(self, job_id: str, history: dict) -> bytes:
        return self._saved_output(job_id, history, "7", "png", MAX_IMAGE)

    def video(self, prompt_id: str, history: dict) -> bytes:
        return self._saved_output(prompt_id, history, "20", "mp4", MAX_VIDEO)

    def music(self, job_id: str, history: dict) -> bytes:
        return self._saved_output(job_id, history, "7", "flac", 32 * 1024**2, audio=True)

    def _saved_output(
        self,
        job_id: str,
        history: dict,
        node_id: str,
        extension: str,
        maximum: int,
        audio: bool = False,
    ) -> bytes:
        try:
            images = history["outputs"][node_id]["audio" if audio else "images"]
            if len(images) != 1:
                raise ValueError
            image = images[0]
            filename = image["filename"]
            suffix = "" if audio else "_"
            if (
                image["type"] != "output"
                or image["subfolder"].replace("\\", "/") != f"artifex/{job_id}"
                or not re.fullmatch(rf"result_\d{{5,}}{suffix}\.{extension}", filename)
            ):
                raise ValueError
        except (KeyError, IndexError, ValueError, TypeError, AttributeError) as exc:
            raise ComfyError("COMFY_OUTPUT_INVALID") from exc
        query = urlencode(
            {"filename": filename, "subfolder": f"artifex/{job_id}", "type": "output"}
        )
        return self._request("GET", f"/view?{query}", maximum=maximum)


def own_prompt(entry: object, identifier: str) -> bool:
    return (
        isinstance(entry, list)
        and len(entry) >= 4
        and entry[1] == identifier
        and isinstance(entry[3], dict)
        and entry[3].get("artifex_job_id") == identifier
    )

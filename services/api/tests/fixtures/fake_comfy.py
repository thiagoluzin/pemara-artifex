"""ComfyUI de teste, identificado como fixture e restrito ao loopback."""

import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from app.generation.registry import ENCODER, GRAPH, HEIGHT, MODEL, VAE, WIDTH


class FakeComfy:
    def __init__(self, root):
        self.root = root
        self.queue = []
        self.finished = {}
        self.submissions = []
        self.cancellations = []
        self.lose_ack = False
        self.disabled_class = None
        self.vram = 31 * 1024**3
        self.version = "0.45.0"
        stream = io.BytesIO()
        Image.new("RGB", (WIDTH, HEIGHT), "teal").save(stream, "PNG")
        self.png = stream.getvalue()
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def send(self, payload):
                raw = (
                    payload
                    if isinstance(payload, bytes)
                    else json.dumps(payload).encode("utf-8")
                )
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                path = urlsplit(self.path)
                if path.path == "/system_stats":
                    self.send(
                        {
                            "system": {
                                "comfyui_version": fixture.version,
                                "ram_free": 64 * 1024**3,
                                "argv": [
                                    "fixture",
                                    "--base-directory",
                                    str(fixture.root),
                                    "--port",
                                    str(fixture.port),
                                    "--listen",
                                    "127.0.0.1",
                                    "--offline",
                                    "--disable-all-custom-nodes",
                                ],
                            },
                            "devices": [
                                {"type": "cuda", "index": 0, "vram_free": fixture.vram}
                            ],
                        }
                    )
                elif path.path.startswith("/object_info/"):
                    name = path.path.split("/")[-1]
                    self.send(
                        {name: _node(name)} if name != fixture.disabled_class else {}
                    )
                elif path.path == "/queue":
                    self.send({"queue_running": [], "queue_pending": fixture.queue})
                elif path.path.startswith("/history/"):
                    identifier = path.path.split("/")[-1]
                    self.send(
                        {identifier: fixture.finished[identifier]}
                        if identifier in fixture.finished
                        else {}
                    )
                elif path.path == "/view":
                    parameters = parse_qs(path.query)
                    assert parameters["subfolder"][0].startswith("artifex/")
                    self.send(fixture.png)
                else:
                    self.send_error(404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/prompt":
                    identifier = body["prompt_id"]
                    fixture.submissions.append(body)
                    fixture.queue.append(
                        [1, identifier, body["prompt"], body["extra_data"], ["7"]]
                    )
                    if fixture.lose_ack:
                        self.close_connection = True
                        return
                    self.send({"prompt_id": identifier, "node_errors": {}})
                elif self.path in ("/queue", "/interrupt"):
                    identifier = (
                        body["delete"][0]
                        if self.path == "/queue"
                        else body["prompt_id"]
                    )
                    fixture.cancellations.append(identifier)
                    fixture.queue[:] = [
                        entry for entry in fixture.queue if entry[1] != identifier
                    ]
                    self.send({})
                else:
                    self.send_error(404)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def succeed(self, identifier, *, invalid_output=False):
        prompt = next(row for row in self.queue if row[1] == identifier)
        self.queue.remove(prompt)
        self.finished[identifier] = {
            "prompt": prompt,
            "outputs": {
                "7": {
                    "images": [
                        {
                            "filename": "result_00001_.png",
                            "type": "output",
                            "subfolder": "arbitrary"
                            if invalid_output
                            else f"artifex/{identifier}",
                        }
                    ]
                }
            },
            "status": {"status_str": "success", "completed": True},
        }


def _node(name):
    graph_node = next(item for item in GRAPH.values() if item["class_type"] == name)
    options = {
        "unet_name": [MODEL],
        "clip_name": [ENCODER],
        "vae_name": [VAE],
        "type": ["minimax"],
        "sampler_name": ["euler"],
        "scheduler": ["simple"],
    }
    required = {
        key: [options[key]] if key in options else ["FIXTURE"]
        for key in graph_node["inputs"]
    }
    return {"input": {"required": required}, "api_node": False}

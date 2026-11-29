"""Run the built web studio and the Edge suites with fresh loopback data."""

import argparse
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_for(url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 20
    while process.poll() is None and time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"O serviço de teste não iniciou em {url}.")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    web = root / "apps" / "web"
    api = root / "services" / "api"
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--dist", type=Path, default=web / "dist")
    args.add_argument("pytest_args", nargs="*")
    cli = args.parse_args()
    dist = cli.dist.resolve()
    if not (dist / "index.html").is_file():
        args.error("Crie o build da interface antes do teste.")
    api_port, web_port = free_port(), free_port()
    while api_port == web_port:
        web_port = free_port()
    origin = f"http://127.0.0.1:{web_port}"
    storage = root / "storage"
    storage.mkdir(exist_ok=True)
    with (
        TemporaryDirectory(prefix="web-test-", dir=storage) as directory,
        ExitStack() as stack,
    ):
        scratch = Path(directory)
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("ARTIFEX_")
        }
        env.update(
            PYTHONPATH=str(api),
            ARTIFEX_DATA_ROOT=str(scratch / "data"),
            ARTIFEX_ARCHIVE_ROOT=str(scratch / "archive"),
            ARTIFEX_BRIDGE_TOKEN=secrets.token_urlsafe(32),
            ARTIFEX_API_PORT=str(api_port),
            ARTIFEX_WEB_PORT=str(web_port),
            ARTIFEX_HOME_TEST_PORT=str(web_port),
            ARTIFEX_WORKSPACE_TEST_PORT=str(web_port),
            ARTIFEX_PHASE06_UI_PORT=str(web_port),
            ARTIFEX_WORKSPACE_ARCHIVE_TEST_ROOT=str(scratch / "archive"),
            ARTIFEX_EXPECT_CODEX="1",
        )
        api_process = subprocess.Popen(
            [sys.executable, str(api / "tests" / "fixtures" / "browser_api.py")],
            cwd=api,
            env=env,
        )
        stack.callback(stop, api_process)
        wait_for(f"http://127.0.0.1:{api_port}/v1/health", api_process)
        web_process = subprocess.Popen(
            [
                "node",
                str(web / "node_modules" / "vite" / "bin" / "vite.js"),
                "preview",
                "--strictPort",
                "--port",
                str(web_port),
                "--outDir",
                str(dist),
            ],
            cwd=web,
            env=env,
        )
        stack.callback(stop, web_process)
        wait_for(origin + "/v1/health", web_process)
        return subprocess.call(
            [sys.executable, "-m", "pytest", "-q", "tests",
             "services/api/tests/test_cut_suggestion.py::test_cut_in_browser", *cli.pytest_args],
            cwd=root,
            env=env,
        )


if __name__ == "__main__":
    raise SystemExit(main())

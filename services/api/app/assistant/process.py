from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

RPC_TIMEOUT = 8
MAX_FRAME_BYTES = 1024 * 1024
DISABLED_FEATURES = (
    "shell_tool",
    "apps",
    "plugins",
    "hooks",
    "memories",
    "multi_agent",
    "multi_agent_v2",
    "in_app_browser",
    "in_app_local_automation",
)


class ConnectionLost(Exception):
    pass


class RpcRejected(Exception):
    pass


class UnsafeConfig(Exception):
    pass


def executable() -> tuple[str, ...]:
    # O PATH da API pode manter o diretório de um pacote Codex já substituído.
    command = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if not command and os.name == "nt":
        command = _installed_windows_codex()
    if not command:
        raise FileNotFoundError
    args = [command, "app-server", "--listen", "stdio://"]
    for option in (
        'model_provider="openai"',
        'chatgpt_base_url="https://chatgpt.com/backend-api/"',
        'web_search="disabled"',
        "project_doc_max_bytes=0",
        "analytics.enabled=false",
        "thread_unload_delay_secs=1",
    ):
        args.extend(("-c", option))
    for name in DISABLED_FEATURES:
        args.extend(("--disable", name))
    return tuple(args)


def _installed_windows_codex() -> str | None:
    windows = os.environ.get("SystemRoot")
    if not windows or not Path(windows).is_absolute():
        return None
    powershell = Path(windows) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run(
            [
                str(powershell), "-NoProfile", "-NonInteractive", "-Command",
                "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); "
                "(Get-AppxPackage -Name OpenAI.Codex | Sort-Object Version -Descending | "
                "Select-Object -First 1).InstallLocation",
            ],
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=4,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    package = Path(result.stdout.strip())
    command = package / "app/resources/codex.exe"
    return str(command) if package.is_absolute() and command.is_file() else None


def process_environment() -> dict[str, str]:
    allowed = {
        "APPDATA",
        "CODEX_HOME",
        "COMSPEC",
        "HOME",
        "HOMEDRIVE",
        "HOMEPATH",
        "LANG",
        "LOCALAPPDATA",
        "PATH",
        "PATHEXT",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "USERPROFILE",
        "WINDIR",
    }
    return {
        name: value for name, value in os.environ.items() if name.upper() in allowed
    }


def enabled_mcp_servers(config: dict[str, Any]) -> list[str]:
    servers = config.get("mcp_servers") or {}
    if not isinstance(servers, dict) or len(servers) > 100:
        raise UnsafeConfig
    names = []
    for name, spec in servers.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", name) or not isinstance(
            spec, dict
        ):
            raise UnsafeConfig
        if spec.get("enabled", True) is not False:
            names.append(name)
    return names


class AppServer:
    """Um único App Server, por JSONL em stdio, pertencente à API local."""

    def __init__(
        self,
        child: asyncio.subprocess.Process,
        notify: Callable[[AppServer, str, dict], None],
    ) -> None:
        self.child = child
        self.notify = notify
        self.serial = 0
        self.pending: dict[int, asyncio.Future[dict]] = {}
        self.reader = asyncio.create_task(self._read())

    @property
    def connected(self) -> bool:
        return not self.reader.done() and self.child.returncode is None

    @classmethod
    async def start(
        cls,
        argv: tuple[str, ...],
        cwd: Path,
        notify: Callable,
        extra_env: dict[str, str] | None = None,
    ) -> AppServer:
        child = await asyncio.create_subprocess_exec(
            *argv,
            cwd=cwd,
            env=process_environment() | (extra_env or {}),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            limit=MAX_FRAME_BYTES,
        )
        server = cls(child, notify)
        try:
            await server.call(
                "initialize",
                {
                    "clientInfo": {
                        "name": "artifex_local",
                        "title": "ARTIFEX",
                        "version": "0.1.0",
                    },
                    "capabilities": None,
                },
            )
            await server._write({"method": "initialized"})
        except (Exception, asyncio.CancelledError):
            await server.close()
            raise
        return server

    async def call(self, method: str, params: dict) -> dict:
        self.serial += 1
        call_id = self.serial
        future = asyncio.get_running_loop().create_future()
        self.pending[call_id] = future
        try:
            async with asyncio.timeout(RPC_TIMEOUT):
                await self._write({"id": call_id, "method": method, "params": params})
                return await future
        finally:
            self.pending.pop(call_id, None)
            if future.done() and not future.cancelled():
                future.exception()

    async def _write(self, message: dict) -> None:
        if not self.connected:
            raise ConnectionLost
        try:
            self.child.stdin.write(
                json.dumps(message, ensure_ascii=True).encode("ascii") + b"\n"
            )
            await self.child.stdin.drain()
        except (ConnectionError, OSError) as exc:
            raise ConnectionLost from exc

    async def _read(self) -> None:
        try:
            while line := await self.child.stdout.readline():
                message = json.loads(line)
                if not isinstance(message, dict):
                    raise ValueError
                method = message.get("method")
                if isinstance(method, str):
                    if "id" in message:
                        # Este cliente não concede aprovações nem executa ferramentas locais.
                        await self._write(
                            {
                                "id": message["id"],
                                "error": {
                                    "code": -32601,
                                    "message": "Unsupported by ARTIFEX",
                                },
                            }
                        )
                    elif isinstance(message.get("params"), dict):
                        self.notify(self, method, message["params"])
                    continue
                call_id = message.get("id")
                future = self.pending.get(call_id) if type(call_id) is int else None
                if future is not None and not future.done():
                    result = message.get("result")
                    if isinstance(result, dict):
                        future.set_result(result)
                    else:
                        future.set_exception(RpcRejected())
        except (ValueError, OSError, ConnectionLost):
            pass
        finally:
            for future in self.pending.values():
                if not future.done():
                    future.set_exception(ConnectionLost())
            self.notify(self, "transport/closed", {})

    async def close(self) -> None:
        self.child.stdin.close()
        try:
            await asyncio.wait_for(self.child.wait(), timeout=2)
        except TimeoutError:
            try:
                self.child.kill()
            except ProcessLookupError:
                pass
            await self.child.wait()
        finally:
            await asyncio.gather(self.reader, return_exceptions=True)

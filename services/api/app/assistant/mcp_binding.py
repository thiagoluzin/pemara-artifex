from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

from app.generation.mcp_stdio import TOOLS

from .process import UnsafeConfig


class ArtifexMcp:
    def __init__(self, token: str, port: int):
        self.name = "artifex_generation_" + secrets.token_hex(4)
        self.cwd = Path(__file__).resolve().parents[2]
        self.command = str(Path(sys.executable).resolve())
        self.args = ["-m", "app.generation.mcp_stdio"]
        self.environment = {
            "ARTIFEX_MCP_TOKEN": token,
            "ARTIFEX_MCP_API_PORT": str(port),
        }

    def overrides(self) -> tuple[str, ...]:
        fields = {
            "command": self.command,
            "args": self.args,
            "cwd": str(self.cwd),
            "env_vars": list(self.environment),
            "enabled_tools": list(TOOLS),
            # A API decide a aprovação de GPU usando a autorização explícita do turno.
            "default_tools_approval_mode": "approve",
        }
        return tuple(
            part
            for key, value in fields.items()
            for part in ("-c", f"mcp_servers.{self.name}.{key}={json.dumps(value)}")
        )

    def verify(self, config: dict, enabled: list[str]) -> None:
        spec = config.get("mcp_servers", {}).get(self.name, {})
        if (
            enabled != [self.name]
            or spec.get("command") != self.command
            or spec.get("args") != self.args
            or spec.get("cwd") != str(self.cwd)
            or spec.get("env_vars") != list(self.environment)
            or set(spec.get("enabled_tools") or []) != set(TOOLS)
            or spec.get("default_tools_approval_mode") != "approve"
            or spec.get("url")
            or spec.get("env")
        ):
            raise UnsafeConfig

    def verify_tools(self, response: dict) -> None:
        entries = response.get("data", [])
        accessible = {
            entry.get("name"): set(entry.get("tools") or {})
            for entry in entries
            if entry.get("tools")
        }
        if accessible != {self.name: set(TOOLS)} or response.get("nextCursor"):
            raise UnsafeConfig

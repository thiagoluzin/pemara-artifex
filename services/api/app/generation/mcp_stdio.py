"""MCP stdio estreito. A API local decide autorizações e persistência."""

from __future__ import annotations

import http.client
import json
import os
import sys

from pydantic import ValidationError

from app.assistant.project_tools import PROJECT_TOOLS
from app.timeline.assistant import TIMELINE_TOOLS

from .contracts import AuthorizationInput, JobInput, StrictModel

MAX_FRAME = 128 * 1024
PROTOCOL = "2025-11-25"


class EmptyInput(StrictModel):
    pass


class ToolCall(StrictModel):
    name: str
    arguments: dict


TOOLS = {
    "artifex_list_engines": (
        EmptyInput,
        "Lista a capacidade local de geração do ARTIFEX.",
    ),
    "artifex_list_profiles": (
        EmptyInput,
        "Apresenta os perfis versionados de geração local do ARTIFEX.",
    ),
    "artifex_create_generation_request": (
        AuthorizationInput,
        "Enfileira a mídia local autorizada na mensagem. Usa o conteúdo, projeto, perfil e limites fixados pelo host. Retorna o jobId real.",
    ),
    "artifex_get_job_status": (
        JobInput,
        "Consulta o job vinculado à autorização e devolve seu status confirmado.",
    ),
    **TIMELINE_TOOLS,
    **PROJECT_TOOLS,
}


def list_tools() -> list[dict]:
    return [
        {
            "name": name,
            "description": description,
            "inputSchema": schema.model_json_schema(),
            "annotations": {
                "readOnlyHint": name
                not in {
                    "artifex_create_generation_request",
                    "artifex_propose_timeline_edit",
                    "artifex_apply_timeline_edit",
                    "artifex_propose_shot",
                    "artifex_propose_revision",
                },
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False,
            },
        }
        for name, (schema, description) in TOOLS.items()
    ]


def call_api(call: ToolCall, token: str, port: int) -> tuple[bool, dict]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(
            "POST",
            "/v1/internal/artifex-mcp",
            call.model_dump_json().encode("utf-8"),
            {"Content-Type": "application/json", "X-Artifex-MCP-Token": token},
        )
        response = connection.getresponse()
        raw = response.read(MAX_FRAME + 1)
        if len(raw) > MAX_FRAME:
            raise ValueError
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError
        # A ferramenta divulga somente campos públicos. O recibo completo fica no ARTIFEX.
        if isinstance(data.get("receipt"), dict):
            data["receipt"].pop("localRelativePath", None)
        return response.status != 200, data
    except (OSError, http.client.HTTPException, ValueError):
        return True, {
            "error": {
                "code": "ARTIFEX_API_UNAVAILABLE",
                "message": "A API do ARTIFEX está indisponível.",
            }
        }
    finally:
        connection.close()


def handle(message: dict, token: str, port: int) -> dict | None:
    method = message.get("method")
    if "id" not in message:
        return None
    params = message.get("params", {})
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    if method == "initialize":
        offered = params.get("protocolVersion") if isinstance(params, dict) else None
        protocol = (
            offered
            if offered in (PROTOCOL, "2025-06-18", "2025-03-26", "2024-11-05")
            else PROTOCOL
        )
        result = {
            "protocolVersion": protocol,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "artifex-generation", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": list_tools()}
    elif method == "tools/call":
        try:
            if not isinstance(params, dict) or set(params) - {
                "name",
                "arguments",
                "_meta",
            }:
                raise ValueError
            call = ToolCall.model_validate(
                {"name": params.get("name"), "arguments": params.get("arguments", {})}
            )
            schema, _ = TOOLS[call.name]
            schema.model_validate(call.arguments)
            error, data = call_api(call, token, port)
        except (ValidationError, ValueError, KeyError):
            error, data = (
                True,
                {
                    "error": {
                        "code": "TOOL_INPUT_INVALID",
                        "message": "Confira os parâmetros da ferramenta.",
                    }
                },
            )
        result = {
            "isError": error,
            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        }
    else:
        return reply | {"error": {"code": -32601, "message": "Method not found"}}
    return reply | {"result": result}


def main() -> None:
    token = os.environ.get("ARTIFEX_MCP_TOKEN", "")
    port = int(os.environ.get("ARTIFEX_MCP_API_PORT", "0"))
    if not token or not 1024 <= port <= 65535:
        raise SystemExit("Sessão MCP do ARTIFEX indisponível.")
    while line := sys.stdin.buffer.readline(MAX_FRAME + 1):
        if len(line) > MAX_FRAME:
            return
        try:
            message = json.loads(line)
            reply = handle(message, token, port) if isinstance(message, dict) else None
        except ValueError:
            reply = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        if reply is not None:
            sys.stdout.buffer.write(
                json.dumps(reply, ensure_ascii=True).encode("ascii") + b"\n"
            )
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()

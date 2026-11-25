"""Subprocesso local com os envelopes JSONL do Codex App Server."""

import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from threading import Lock, Timer
from uuid import uuid4

from app.assistant.process import DISABLED_FEATURES

write_lock = Lock()
threads = {}
active = {}
account_type = sys.argv[1]
legacy_enabled = "mcp_servers.legacy.enabled=false" not in sys.argv[2:]
servers = {"legacy": {"enabled": legacy_enabled}}
for argument in sys.argv[2:]:
    if argument.startswith("mcp_servers.artifex_generation_"):
        key, raw = argument.split("=", 1)
        _, name, field = key.split(".")
        servers.setdefault(name, {})[field] = json.loads(raw)


@contextmanager
def mcp_session():
    name, spec = next(
        (name, spec)
        for name, spec in servers.items()
        if name.startswith("artifex_generation_")
    )
    assert spec["default_tools_approval_mode"] == "approve"
    with subprocess.Popen(
        [spec["command"], *spec["args"]],
        cwd=spec["cwd"],
        env=os.environ,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as process:

        def invoke(method, params=None):
            process.stdin.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": method,
                        "params": params or {},
                    }
                )
                + "\n"
            )
            process.stdin.flush()
            return json.loads(process.stdout.readline())["result"]

        invoke("initialize", {"protocolVersion": "2025-11-25"})
        yield name, invoke
        process.stdin.close()
        process.wait(timeout=5)


def write(message):
    with write_lock:
        print(json.dumps(message), flush=True)


def result(message, value):
    write({"id": message["id"], "result": value})


def notify(method, **params):
    write({"method": method, "params": params})


def completed(thread_id, turn_id, status, items=None, error=None):
    notify(
        "turn/completed",
        threadId=thread_id,
        turn={
            "id": turn_id,
            "status": status,
            "items": items or [],
            "error": error,
        },
    )


def finish_reply(thread_id, turn_id, text):
    item = {"id": "message", "type": "agentMessage", "text": text}
    notify("item/completed", threadId=thread_id, turnId=turn_id, item=item)
    completed(thread_id, turn_id, "completed", [item])


for line in sys.stdin:
    msg = json.loads(line)
    params = msg.get("params", {})
    method = msg.get("method")
    if method == "initialize":
        result(msg, {"userAgent": "fixture-app-server"})
    elif method == "config/read":
        result(
            msg,
            {
                "config": {
                    "model_provider": "openai",
                    "web_search": "disabled",
                    "features": dict.fromkeys(DISABLED_FEATURES, False),
                    "mcp_servers": servers,
                }
            },
        )
    elif method == "account/read":
        if account_type == "none":
            result(msg, {"account": None, "requiresOpenaiAuth": True})
        else:
            result(msg, {"account": {"type": account_type, "email": "PRIVATE_ACCOUNT"}})
    elif method == "thread/start":
        assert (
            not legacy_enabled
            and params["ephemeral"]
            and params["approvalPolicy"] == "never"
        )
        assert params["sandbox"] == "read-only"
        thread_id = f"thread-{len(threads) + 1}"
        threads[thread_id] = 0
        result(
            msg,
            {
                "thread": {"id": thread_id, "ephemeral": True, "path": None},
                "approvalPolicy": "never",
                "sandbox": {"type": "readOnly", "networkAccess": False},
                "modelProvider": "openai",
            },
        )
    elif method == "mcpServerStatus/list":
        with mcp_session() as (name, invoke):
            tools = {tool["name"]: tool for tool in invoke("tools/list")["tools"]}
        result(msg, {"data": [{"name": name, "tools": tools}], "nextCursor": None})
    elif method == "turn/start":
        thread_id = params["threadId"]
        threads[thread_id] += 1
        turn_id = f"turn-{threads[thread_id]}"
        active[thread_id] = turn_id
        prompt = params["input"][0]["text"]
        assert prompt.startswith("Contexto selecionado no ARTIFEX:")

        # O App Server pode emitir eventos antes da confirmação da chamada.
        notify(
            "turn/started",
            threadId=thread_id,
            turn={"id": turn_id, "status": "inProgress"},
        )
        notify(
            "item/agentMessage/delta",
            threadId="other-thread",
            turnId=turn_id,
            itemId="ignored",
            delta="PRIVATE_OTHER_THREAD",
        )
        notify(
            "item/agentMessage/delta",
            threadId=thread_id,
            turnId="other-turn",
            itemId="ignored",
            delta="PRIVATE_OTHER_TURN",
        )
        notify(
            "item/agentMessage/delta",
            threadId=thread_id,
            turnId=turn_id,
            itemId="message",
            delta="O farol",
        )
        result(msg, {"turn": {"id": turn_id, "status": "inProgress"}})

        authorization = re.search(r"authorizationId=([a-f0-9-]{36})", prompt)
        if authorization and ("artifex_propose_shot" in prompt or "artifex_propose_revision" in prompt):
            scope = {"authorizationId": authorization[1]}
            with mcp_session() as (_, invoke):
                def tool(name, **fields):
                    reply = invoke("tools/call", {"name": name, "arguments": scope | fields})
                    return json.loads(reply["content"][0]["text"])

                project = tool("artifex_get_project")
                assert tool("artifex_list_projects")["items"] == [project]
                assert tool("artifex_get_assets") == {"items": []}
                scene = tool("artifex_list_scenes")["items"][0]
                if "artifex_propose_revision" in prompt:
                    take = tool("artifex_list_scenes", sceneId=scene["id"])["items"][0]
                    name, target = "artifex_propose_revision", {"takeId": take["id"]}
                else:
                    name, target = "artifex_propose_shot", {"sceneId": scene["id"]}
                for field, identifier in target.items():
                    assert f"{field}={identifier}" in prompt
                arguments = target | {"title": "Plano do farol", "direction": "O farol acende sobre a maré."}
                target_field = next(iter(target))
                alternative = arguments | {target_field: str(uuid4())}
                assert tool(name, **alternative)["error"]["code"] == "DRAFT_OUT_OF_SCOPE"
                draft = tool(name, **arguments)
                assert draft == tool(name, **arguments)
                assert draft["status"] == "PENDING"
                assert tool("artifex_create_generation_request")["error"]["code"] == "GENERATION_APPROVAL_REQUIRED"
            finish_reply(thread_id, turn_id, "Fixture MCP: rascunho registrado.")
            continue
        if authorization and "artifex_get_timeline_context" in prompt:
            with mcp_session() as (_, invoke):
                scope = {"authorizationId": authorization[1]}

                def tool(name, **arguments):
                    reply = invoke(
                        "tools/call", {"name": name, "arguments": scope | arguments}
                    )
                    assert not reply["isError"], reply
                    return json.loads(reply["content"][0]["text"])

                context = tool("artifex_get_timeline_context")
                clip = context["clip"]
                if "Retire a imagem fixa de abertura." in prompt:
                    assert context["openingStill"]["nextClipId"] == clip["id"]
                    assert (
                        context["openingStill"]["durationFrames"] == 2 * context["fps"]
                    )
                    assert context["occupiedRanges"][0]["mediaKind"] == "image"
                    operation = {"op": "cut_opening_still", "clipId": clip["id"]}
                else:
                    assert "Corte o primeiro segundo deste clipe." in prompt
                    operation = {
                        "op": "trim",
                        "clipId": clip["id"],
                        "sourceInFrame": clip["sourceInFrame"] + int(context["fps"]),
                        "sourceOutFrame": clip["sourceOutFrame"],
                    }
                proposed = tool(
                    "artifex_propose_timeline_edit",
                    operations=[operation],
                )
                arguments = dict(
                    proposalId=proposed["proposalId"],
                    expectedRevision=context["revision"],
                )
                applied = tool("artifex_apply_timeline_edit", **arguments)
                assert applied == tool("artifex_apply_timeline_edit", **arguments)
            finish_reply(
                thread_id,
                turn_id,
                f"Fixture MCP: revisão {applied['revision']} registrada.",
            )
            continue
        if authorization:
            if "Fixture de queda antes da geração" in prompt:
                break
            tool = {
                "name": "artifex_create_generation_request",
                "arguments": {"authorizationId": authorization[1]},
            }
            with mcp_session() as (_, invoke):
                first = invoke("tools/call", tool)
                second = invoke("tools/call", tool)
            assert first == second
            data = json.loads(first["content"][0]["text"])
            if "Fixture de queda após a geração" in prompt:
                assert data["jobId"]
                break
            finish_reply(
                thread_id,
                turn_id,
                f"Fixture MCP: {data.get('jobId') or data['error']['code']}",
            )
            continue

        if "Fixture de queda" in prompt:
            break
        if "Fixture de limite" in prompt:
            completed(
                thread_id,
                turn_id,
                "failed",
                error={
                    "message": "PRIVATE_DIAGNOSTIC",
                    "codexErrorInfo": "usageLimitExceeded",
                },
            )
        elif "Fixture de cancelamento" not in prompt and "Fixture de timeout" not in prompt:
            preference = (
                " Preferência de 30 s recebida."
                if "Duração desejada: 30 s." in prompt
                else ""
            )
            text = f"O farol acende. Resposta {threads[thread_id]}.{preference}"
            timer = Timer(0.8, finish_reply, [thread_id, turn_id, text])
            timer.daemon = True
            timer.start()
    elif method == "turn/interrupt":
        assert active[params["threadId"]] == params["turnId"]
        result(msg, {})
        completed(params["threadId"], params["turnId"], "interrupted")
    elif method == "thread/unsubscribe":
        result(msg, {"status": "unsubscribed"})

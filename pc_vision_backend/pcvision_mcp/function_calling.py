"""S12 function-calling adapter for *future* model runtimes.

Demonstrates how MCP JSON schemas become model tool definitions. No LLM inference
or autonomous tool selection is claimed here; that is the later S14–S16 work.
"""
from __future__ import annotations

import json

# The model must not invent tools outside this small, explicit POC subset.
MODEL_TOOLS = frozenset({"cv_blur", "cv_canny_edges", "cv_gray_world", "cv_gaussian_filter"})


def to_model_tools(mcp_tools: list[dict], allowed: set[str] | frozenset[str] = MODEL_TOOLS) -> list[dict]:
    """Convert MCP tools/list to OpenAI-compatible function definition objects.

    The future inference runtime may use a different wire format; the mapping is
    deliberately isolated so it can be adapted without changing the CV executor.
    """
    selected = []
    seen = set()
    for item in mcp_tools:
        name = item.get("name")
        if name not in allowed or name in seen:
            continue
        schema = item.get("input_schema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            continue
        selected.append({"type": "function", "function": {
            "name": name, "description": item.get("description") or name,
            "parameters": schema,
        }})
        seen.add(name)
    return selected


def decode_tool_call(name: str, arguments: str | dict,
                     allowed: set[str] | frozenset[str] = MODEL_TOOLS) -> tuple[str, dict]:
    """Reject hallucinated tool names and malformed JSON before MCP tools/call."""
    if name not in allowed:
        raise ValueError("Запрошенный моделью MCP-инструмент не разрешён")
    if isinstance(arguments, str):
        if len(arguments) > 8192:
            raise ValueError("Слишком большой объект аргументов function calling")
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError as exc:
            raise ValueError("Модель вернула некорректный JSON аргументов") from exc
    if not isinstance(arguments, dict) or any(not isinstance(k, str) for k in arguments):
        raise ValueError("Аргументы function calling должны быть JSON-объектом")
    return name, arguments


async def dispatch_model_tool_call(mcp_client, name: str, arguments: str | dict) -> dict:
    """Single-call demonstrator: model output → whitelist → protocol tools/call."""
    name, args = decode_tool_call(name, arguments)
    return await mcp_client.call_tool(name, args)

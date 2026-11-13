"""S12 function-calling adapter for *future* model runtimes.

Demonstrates how MCP JSON schemas become model tool definitions. No LLM inference
or autonomous tool selection is claimed here; that is the later S14–S16 work.
"""
from __future__ import annotations

import json

from vision.core.registry import REGISTRY

# S13: only exact names derived from the trusted CV registry are permitted.
# For a small LLM context select a subset with allowed=... in to_model_tools.
MODEL_TOOLS = frozenset(f"cv_{key}" for key in REGISTRY)


def tools_for_categories(categories: set[str] | frozenset[str]) -> frozenset[str]:
    """Pick a small relevant model tool subset using trusted Android catalog categories.

    Intended for an S14+ planner; never accept an arbitrary tool name as authorization.
    """
    accepted = {category.casefold() for category in categories}
    return frozenset(f"cv_{method_id}" for method_id, item in REGISTRY.items()
                     if item.category.casefold() in accepted)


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

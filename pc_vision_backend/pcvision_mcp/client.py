"""Django-side MCP client adapter. No LLM is connected in S12.

The adapter uses protocol tools/list + tools/call; it never imports CV executor.
"""
from __future__ import annotations

from fastmcp import Client

from vision.core.registry import REGISTRY
from urllib.parse import urlsplit


class PCVisionMCPClient:
    def __init__(self, url: str = "http://127.0.0.1:8765/mcp"):
        parts = urlsplit(url)
        if (parts.scheme != "http" or parts.hostname not in ("localhost", "127.0.0.1")
                or parts.username or parts.password or not parts.port or
                parts.path != "/mcp" or parts.query or parts.fragment):
            raise ValueError("S12 MCP client requires http://127.0.0.1:PORT/mcp")
        self.url = url

    async def list_tools(self) -> list[dict]:
        async with Client(self.url) as client:
            tools = await client.list_tools()
            return [{"name": tool.name, "description": tool.description,
                     "input_schema": tool.input_schema} for tool in tools]

    async def call_tool(self, name: str, arguments: dict) -> dict:
        utilities = {"list_methods", "get_method", "ingest_image", "get_image_info",
                     "get_result_image", "get_result_preview", "apply_cv_method"}
        if name not in utilities and not (name.startswith("cv_") and name[3:] in REGISTRY):
            raise ValueError("MCP tool is not on the S12 whitelist")
        async with Client(self.url) as client:
            result = await client.call_tool(name, arguments)
            if result.is_error:
                raise RuntimeError("MCP tool returned an error")
            if not isinstance(result.data, dict):
                raise RuntimeError("MCP response is not a structured object")
            return result.data

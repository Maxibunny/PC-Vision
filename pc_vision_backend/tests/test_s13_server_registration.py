"""Import the S13 server with a contract-only FastMCP substitute.

This checks registration of both handwritten and generated tools when FastMCP
cannot be installed; it is *not* a replacement for a real wire-protocol test.
"""
import importlib
import sys
import types
import unittest
from unittest.mock import patch

from vision.core.registry import REGISTRY


class ContractFastMCP:
    def __init__(self, *args, **kwargs):
        self.tools = {}
        self.resources = {}

    def tool(self, *args, **kwargs):
        def decorate(fn):
            name = kwargs.get("name") or fn.__name__
            if name in self.tools:
                raise AssertionError(f"Duplicate FastMCP registration: {name}")
            self.tools[name] = fn
            return fn
        return decorate

    def resource(self, uri):
        def decorate(fn):
            self.resources[uri] = fn
            return fn
        return decorate

    def run(self, **kwargs):
        raise RuntimeError("Not a real transport; use FastMCP protocol tests")


class MCPServerRegistrationTests(unittest.TestCase):
    def test_registration_of_117_cv_and_12_service_ai_tools(self):
        # If real FastMCP is available the wire test checks its API; this
        # registration contract catches name collisions even offline.
        package = types.ModuleType("fastmcp")
        package.__path__ = []
        package.FastMCP = ContractFastMCP
        package.Client = object
        exceptions = types.ModuleType("fastmcp.exceptions")
        exceptions.ToolError = type("ToolError", (Exception,), {})
        utilities = types.ModuleType("fastmcp.utilities")
        utilities.__path__ = []
        types_module = types.ModuleType("fastmcp.utilities.types")
        types_module.Image = type("MCPImage", (), {"__init__": lambda self, **kwargs: None})
        fake = {"fastmcp": package, "fastmcp.exceptions": exceptions,
                "fastmcp.utilities": utilities, "fastmcp.utilities.types": types_module}
        original = sys.modules.pop("pcvision_mcp.server", None)
        try:
            with patch.dict(sys.modules, fake):
                server = importlib.import_module("pcvision_mcp.server")
                names = set(server.mcp.tools)
                expected = {f"cv_{key}" for key in REGISTRY}
                expected |= {"list_methods", "get_method", "ingest_image", "get_image_info",
                             "get_result_image", "get_result_preview", "apply_cv_method"}
                expected |= {"list_neural_models", "ai_object_detection", "ai_saliency_segmentation",
                             "ai_background_removal", "ai_super_resolution"}
                self.assertEqual(names, expected)
                self.assertEqual(len(names), 129)
                self.assertIn("pcvision://images/{image_id}", server.mcp.resources)
        finally:
            sys.modules.pop("pcvision_mcp.server", None)
            if original is not None:
                sys.modules["pcvision_mcp.server"] = original

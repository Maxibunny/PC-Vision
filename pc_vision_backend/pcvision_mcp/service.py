"""Transport-independent MCP actions backed by the existing CV executor."""
from __future__ import annotations

import logging
import uuid

from vision.core.executor import UnknownMethod, execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog, validate_parameters
from vision.methods.image_matching import RegistrationFailed
from vision.methods.documents_s09 import DocumentNotFound
from vision.methods.ocr_s09 import OCRUnavailable
from vision.methods.comparison_s11 import ComparisonNotPossible

from .storage import MCPImageError, MCPImageStore
from vision.neural.inference import NeuralError
from vision.neural import models as neural_models
from vision.neural.inference import execute as neural_execute

logger = logging.getLogger(__name__)


class MCPService:
    def __init__(self, store: MCPImageStore | None = None):
        self.store = store or MCPImageStore()

    @staticmethod
    def _safe(function):
        try:
            return {"ok": True, **function()}
        except MCPImageError as exc:
            return {"ok": False, "error": {"code": exc.code, "message": str(exc)}}
        except NeuralError as exc:
            return {"ok": False, "error": {"code": exc.code, "message": str(exc)}}
        except UnknownMethod as exc:
            return {"ok": False, "error": {"code": "UNKNOWN_METHOD", "message": str(exc)}}
        except InvalidParameters as exc:
            return {"ok": False, "error": {"code": "INVALID_PARAM", "message": str(exc)}}
        except (RegistrationFailed, DocumentNotFound, OCRUnavailable, ComparisonNotPossible) as exc:
            return {"ok": False, "error": {"code": "PROCESSING_NOT_POSSIBLE", "message": str(exc)}}
        except Exception:
            ticket = str(uuid.uuid4())
            logger.exception("MCP internal error (ticket=%s)", ticket)
            return {"ok": False, "error": {"code": "PROCESSING_FAILED", "message": "Не удалось выполнить MCP-операцию", "debug_id": ticket}}

    def list_methods(self, category: str = "") -> dict:
        # No read access to files is needed for discovery.
        methods = [{"method_id": item["method_id"], "name_ru": item["name_ru"],
                    "category": item["category"], "input_types": item["input_types"],
                    "output_types": item["output_types"], "mcp_tool": item["mcp_tool"]} for item in catalog()["methods"]]
        if category:
            methods = [item for item in methods if item["category"].casefold() == category.casefold()]
        return {"ok": True, "count": len(methods), "methods": methods}

    def get_method(self, method_id: str) -> dict:
        if method_id not in REGISTRY:
            return {"ok": False, "error": {"code": "UNKNOWN_METHOD", "message": "Метод не найден"}}
        return {"ok": True, "method": REGISTRY[method_id].as_dict()}

    def ingest_image(self, image_base64: str, mime_type: str, sha256: str = "", pipeline: bool = False) -> dict:
        return self._safe(lambda: {"image": self.store.ingest_base64(image_base64, mime_type, sha256, pipeline=pipeline)})

    def get_image_info(self, image_id: str) -> dict:
        return self._safe(lambda: {"image": self.store.get_metadata(image_id)})

    def get_result_image(self, image_id: str) -> dict:
        return self._safe(lambda: {"image": self.store.image_base64(image_id)})

    def apply_method(self, image_id: str, method_id: str, parameters: dict | None = None,
                     reference_image_id: str = "") -> dict:
        def work():
            # Parameters are validated by the *same* registry/executor as REST.
            if method_id not in REGISTRY:
                raise UnknownMethod(f"Неизвестный метод: {method_id}")
            validated = validate_parameters(method_id, parameters or {})
            pipeline = self.store.get_metadata(image_id).get("kind") in ("pipeline_upload", "pipeline_result")
            image = self.store.load(image_id)
            secondary = self.store.load(reference_image_id) if reference_image_id else None
            result = execute(image, method_id, validated, secondary_image=secondary)
            extra = {}
            for key, value in list(result.info.items()):
                if key.startswith("pcvision_"):
                    extra[key.removeprefix("pcvision_")] = value
            force_png = REGISTRY[method_id].result_type in (
                "MASK", "OVERLAY", "ANALYSIS", "SPECTRUM", "DETAIL", "SCAN", "OCR", "COLORMAP"
            ) or method_id == "posterize_effect"
            record = self.store.save_result(result, source_id=image_id,
                                            method_id=method_id, parameters=validated,
                                            extra=extra, force_png=force_png, pipeline=pipeline)
            return {"result_id": record["image_id"], "image": record,
                    "method_id": method_id, "reference_image_id": reference_image_id or None,
                    "output_type": REGISTRY[method_id].result_type}
        return self._safe(work)


    def list_neural_models(self) -> dict:
        """S17 separately reports model readiness; not part of 117 deterministic CV tools."""
        return {"ok": True, **neural_models.catalog()}

    def apply_neural(self, image_id: str, method_id: str, parameters: dict | None = None) -> dict:
        def work():
            if method_id not in neural_models.OPERATIONS:
                raise NeuralError("UNKNOWN_METHOD", "Нейросетевой метод не найден")
            image = self.store.load(image_id)
            result, metrics = neural_execute(image, method_id, parameters)
            record = self.store.save_result(
                result, source_id=image_id, method_id=method_id,
                parameters=parameters or {}, extra={"neural": metrics}, force_png=True)
            return {"result_id": record["image_id"], "image": record,
                    "model": neural_models.OPERATIONS[method_id].model_key,
                    "method_id": method_id, "metadata": metrics, "generative_edit": False}
        return self._safe(work)

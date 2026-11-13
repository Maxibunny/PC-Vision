"""REST-контроллеры: маршруты не содержат реализаций CV алгоритмов."""
import logging
import time
import uuid

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from vision.core.executor import UnknownMethod, execute
from vision.core.image_io import InvalidImage, as_data_uri, read_image
from vision.core.registry import REGISTRY, InvalidParameters, catalog, validate_parameters
from vision.methods.image_matching import RegistrationFailed
from vision.methods.documents_s09 import DocumentNotFound
from vision.methods.ocr_s09 import OCRUnavailable
from vision.methods.comparison_s11 import ComparisonNotPossible
from vision.methods import segmentation as s06
from vision.methods import image_analysis as s07_analysis

logger = logging.getLogger(__name__)


def api_error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse({"code": code, "error": message, "user_message": message,
                         "debug_id": str(uuid.uuid4())}, status=status)


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "message": "PC Vision backend is running"})


@require_GET
def methods_catalog(request):
    return JsonResponse(catalog())


@csrf_exempt
def process_image(request):
    """Совместимый контракт multipart: image + method + legacy-параметры."""
    if request.method != "POST":
        return api_error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    if "image" not in request.FILES:
        return api_error("INVALID_IMAGE", "Файл изображения не передан", 400)
    try:
        image = read_image(request.FILES["image"])
        method_id = request.POST.get("method", "grayscale_weighted")
        supplied = {key: request.POST.get(key) for key in request.POST if key != "method"}
        second = None
        if method_id in REGISTRY and "REFERENCE_IMAGE" in REGISTRY[method_id].input_types:
            if "reference_image" not in request.FILES:
                return api_error("MISSING_SECOND_IMAGE", "Выберите вторую фотографию B", 400)
            second = read_image(request.FILES["reference_image"])
        start = time.monotonic()
        processed = execute(image, method_id, supplied, secondary_image=second)
        elapsed = round((time.monotonic() - start) * 1000)
        comparison = processed.info.pop("pcvision_comparison", None)
        feature_metrics = processed.info.pop("pcvision_feature_metrics", None)
        document = processed.info.pop("pcvision_document", None)
        ocr = processed.info.pop("pcvision_ocr", None)
        pipeline_steps = processed.info.pop("pcvision_pipeline_steps", None)
        metrics = None
        if method_id == "connected_components":
            params = validate_parameters(method_id, supplied)
            metrics = s06.component_metrics(image, **params)
        if method_id == "image_statistics":
            try:
                analysis = s07_analysis.analyze(image)
            except ValueError as exc:
                return api_error("NO_OPAQUE_PIXELS", str(exc), 422)
        else:
            analysis = None
        return JsonResponse({
            "analysis": analysis,
            "comparison": comparison,
            "metrics": metrics,
            "feature_metrics": feature_metrics,
            "document": document,
            "ocr": ocr,
            "pipeline_steps": pipeline_steps,
            "original": as_data_uri(image),
            "processed": as_data_uri(processed, force_png=REGISTRY[method_id].result_type in ("MASK", "OVERLAY", "ANALYSIS", "SPECTRUM", "DETAIL", "SCAN", "OCR", "COLORMAP") or method_id == "posterize_effect"),
            "method": method_id,
            "duration_ms": elapsed,
        })
    except ComparisonNotPossible as exc:
        return api_error("COMPARISON_SIZE_MISMATCH", str(exc), 422)
    except DocumentNotFound as exc:
        return api_error("DOCUMENT_NOT_FOUND", str(exc), 422)
    except OCRUnavailable as exc:
        return api_error("OCR_UNAVAILABLE", str(exc), 422)
    except RegistrationFailed as exc:
        return api_error("REGISTRATION_FAILED", str(exc), 422)
    except InvalidImage as exc:
        return api_error("INVALID_IMAGE", str(exc), 400)
    except UnknownMethod as exc:
        return api_error("UNKNOWN_METHOD", str(exc), 400)
    except InvalidParameters as exc:
        # Не возвращаем внутренние traceback и детали несвязанных полей.
        logger.info("Некорректные параметры метода: %s", exc)
        return api_error("INVALID_PARAM", "Некорректные параметры метода. Проверьте диапазоны и значения.", 400)
    except Exception:
        logger.exception("Ошибка обработки изображения")
        return api_error("PROCESSING_FAILED", "Не удалось обработать изображение", 500)

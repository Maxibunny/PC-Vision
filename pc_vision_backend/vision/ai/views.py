"""S14: REST chat on top of a local VLM, distinct from S15 tool execution."""
import json
import logging
import uuid

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from vision.ai.adapter import ModelFailure, OllamaAdapter, clean_history
from vision.core.image_io import InvalidImage, read_image

logger = logging.getLogger(__name__)


def _error(code, message, status):
    return JsonResponse({"code": code, "error": message, "user_message": message,
                         "debug_id": str(uuid.uuid4())}, status=status)


@require_GET
def ai_status(request):
    try:
        status = OllamaAdapter().status()
        return JsonResponse(status)
    except ModelFailure as exc:
        return _error(exc.code, exc.user_message, 503 if exc.code == "MODEL_UNAVAILABLE" else 400)


@csrf_exempt
def ai_chat(request):
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    try:
        prompt = request.POST.get("prompt", "")
        raw_history = request.POST.get("history", "[]")
        if len(raw_history) > 18000:
            raise ModelFailure("INVALID_PARAM", "История сообщений слишком длинная")
        try:
            history = clean_history(json.loads(raw_history))
        except (ValueError, TypeError) as exc:
            raise ModelFailure("INVALID_PARAM", "История должна быть JSON-массивом") from exc
        image = read_image(request.FILES["image"]) if "image" in request.FILES else None
        if image is None and not history:
            raise ModelFailure("INVALID_IMAGE", "Выберите фотографию для анализа")
        secondary = read_image(request.FILES["reference_image"]) if "reference_image" in request.FILES else None
        answer = OllamaAdapter().chat(prompt, image, history, second_image=secondary)
        return JsonResponse({**answer, "executed_tools": [], "image_processed": False})
    except InvalidImage as exc:
        return _error("INVALID_IMAGE", str(exc), 400)
    except ModelFailure as exc:
        code = exc.code
        status = 504 if code == "TOOL_TIMEOUT" else 503 if code == "MODEL_UNAVAILABLE" else 400
        return _error(code, exc.user_message, status)
    except Exception:
        logger.exception("VLM failed")
        return _error("PROCESSING_FAILED", "Ошибка анализа изображения", 500)

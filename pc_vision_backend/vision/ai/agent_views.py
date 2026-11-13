"""S15 two-phase REST entry points: propose → explicit approval → MCP tools/call."""
from __future__ import annotations

import hashlib
import logging
import uuid

from asgiref.sync import async_to_sync
from django.core import signing
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from vision.ai.agent import AgentError, perform, propose, working_dimensions
from vision.ai.adapter import ModelFailure
from vision.core.image_io import MAX_UPLOAD_BYTES, InvalidImage, read_image

logger = logging.getLogger(__name__)
SALT = "pcvision.s15.agent.confirmed.v1"
PLAN_TTL_SECONDS = 5 * 60


def _error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse({"code": code, "user_message": message,
                         "debug_id": str(uuid.uuid4())}, status=status)


def _image(request, name: str, required: bool):
    uploaded = request.FILES.get(name)
    if uploaded is None:
        if required:
            raise AgentError("INVALID_IMAGE", "Сначала выберите фотографию A")
        return None, None
    if uploaded.size > MAX_UPLOAD_BYTES:
        raise InvalidImage("Файл превышает 12 МиБ")
    raw = uploaded.read(MAX_UPLOAD_BYTES + 1)
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise InvalidImage("Недопустимый размер файла")
    uploaded.seek(0)
    return read_image(uploaded), hashlib.sha256(raw).hexdigest()


def _failure(exc: Exception) -> JsonResponse:
    if isinstance(exc, (InvalidImage, AgentError, ModelFailure)):
        code = getattr(exc, "code", "INVALID_IMAGE")
        status = 504 if code == "TOOL_TIMEOUT" else 503 if code in {
            "MCP_UNAVAILABLE", "MODEL_UNAVAILABLE", "MCP_FAILED",
        } else 400
        return _error(code, str(exc), status)
    if isinstance(exc, (OSError, TimeoutError, ConnectionError, RuntimeError)):
        logger.exception("S15 MCP connection failed")
        return _error("MCP_UNAVAILABLE", "MCP недоступен. Запустите 04_START_MCP.cmd", 503)
    logger.exception("Unexpected S15 agent exception")
    return _error("AGENT_FAILED", "Не удалось выполнить агентный запрос", 500)


@csrf_exempt
def agent_plan(request):
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    try:
        image, digest = _image(request, "image", required=True)
        ref, ref_digest = _image(request, "reference_image", required=False)
        prompt = request.POST.get("prompt", "")
        plan = async_to_sync(propose)(prompt, image, has_reference=ref is not None)
        # Never sign arbitrary model JSON: only normalized, registry-validated plan.
        token = signing.dumps({"tool_name": plan["tool_name"],
                               "method_id": plan["method_id"],
                               "parameters": plan["parameters"],
                               "sha256_a": digest, "sha256_b": ref_digest}, salt=SALT)
        return JsonResponse({"plan_token": token, "method_id": plan["method_id"],
                             "tool_name": plan["tool_name"], "name_ru": plan["name_ru"],
                             "category": plan["category"], "parameters": plan["parameters"],
                             "reason": plan["reason"], "confidence": plan["confidence"],
                             "candidate_count": plan["candidate_count"],
                             "expires_in_seconds": PLAN_TTL_SECONDS,
                             "requires_confirmation": True, "executed_tools": [],
                             "original_size": list(image.size),
                             "working_size": list(working_dimensions(image)),
                             "downscaled": working_dimensions(image) != image.size})
    except Exception as exc:
        return _failure(exc)


@csrf_exempt
def agent_execute(request):
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    try:
        token = request.POST.get("plan_token", "")
        if not isinstance(token, str) or not token or len(token) > 12000:
            raise AgentError("INVALID_PLAN", "План не выбран. Сначала создайте предложение")
        try:
            plan = signing.loads(token, salt=SALT, max_age=PLAN_TTL_SECONDS)
        except signing.SignatureExpired as exc:
            raise AgentError("PLAN_EXPIRED", "Время подтверждения истекло. Постройте новый план") from exc
        except signing.BadSignature as exc:
            raise AgentError("INVALID_PLAN", "Подпись плана недействительна") from exc
        if not isinstance(plan, dict):
            raise AgentError("INVALID_PLAN", "Недопустимая структура плана")
        image, digest = _image(request, "image", required=True)
        ref, ref_digest = _image(request, "reference_image", required=False)
        if digest != plan.get("sha256_a") or ref_digest != plan.get("sha256_b"):
            raise AgentError("IMAGE_CHANGED", "Фотографии изменились после составления плана")
        result = async_to_sync(perform)(plan, image, reference=ref)
        return JsonResponse({**result, "executed_tools": [plan["tool_name"]],
                             "image_processed": True, "message": "MCP-инструмент выполнил обработку"})
    except Exception as exc:
        return _failure(exc)

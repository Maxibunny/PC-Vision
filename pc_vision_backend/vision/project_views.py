"""S20: immutable photo projects. Media never exposed through MEDIA_URL."""
import hashlib
import io
import os
import hmac
import json
import logging
import time
import uuid

from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.http import FileResponse, JsonResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from vision.core.executor import UnknownMethod, execute
from vision.core.image_io import InvalidImage, MAX_UPLOAD_BYTES, read_image
from vision.core.registry import REGISTRY, InvalidParameters, validate_parameters
from vision.models import ImageAsset, ImageVersion, PhotoProject, EditRun

logger = logging.getLogger(__name__)
MAX_JSON_BYTES = 32 * 1024
MAX_RESULT_BYTES = 48 * 1024 * 1024
MIME_BY_FORMAT = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
EXT_BY_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def _error(code, message, status=400):
    return JsonResponse({"code": code, "error": message, "user_message": message}, status=status)


def _access_error(request):
    """Protect private assets: configured token, or loopback-only manual development.

    An extra non-simple request header on local mutations prevents HTML form CSRF.
    No untrusted proxy should expose the local-only fallback to a network.
    """
    token = os.getenv("PCVISION_PROJECT_TOKEN", "")
    if token:
        if hmac.compare_digest(request.headers.get("X-PCVision-Token", ""), token):
            return None
        return _error("PROJECT_UNAUTHORIZED", "Неверный токен доступа к проектам", 403)
    if request.META.get("REMOTE_ADDR", "") not in ("127.0.0.1", "::1"):
        return _error("PROJECT_LOCAL_ONLY", "Для доступа из сети задайте PCVISION_PROJECT_TOKEN", 403)
    if request.method in ("POST", "DELETE", "PATCH", "PUT") and request.headers.get("X-PCVision-Local") != "1":
        return _error("PROJECT_LOCAL_HEADER_REQUIRED", "Для локальных изменений укажите X-PCVision-Local: 1", 403)
    return None


def _json_body(request):
    if len(request.body) > MAX_JSON_BYTES:
        raise ValueError("JSON-запрос превышает 32 КиБ")
    try:
        result = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Ожидается корректный JSON") from exc
    if not isinstance(result, dict):
        raise ValueError("Ожидается JSON-объект")
    return result


def _version_data(version):
    return {
        "id": str(version.pk),
        "parent_version_id": str(version.parent_id) if version.parent_id else None,
        "asset_id": str(version.asset_id),
        "content_type": version.asset.content_type,
        "sha256": version.asset.sha256,
        "method_id": version.method_id,
        "parameters": version.parameters,
        "duration_ms": version.duration_ms,
        "created_at": version.created_at.isoformat(),
        "width": version.asset.width,
        "height": version.asset.height,
        "image_url": f"/api/projects/{version.project_id}/versions/{version.id}/image/",
    }


def _project_data(project, include_versions=False):
    data = {
        "id": str(project.pk),
        "title": project.title,
        "current_version_id": str(project.current_version_id) if project.current_version_id else None,
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }
    if include_versions:
        versions = project.versions.select_related("asset").order_by("created_at", "id")
        data["versions"] = [_version_data(version) for version in versions]
    return data


def _save_asset(project, raw, *, role, content_type, size):
    """Caller owns transaction and deletes stored file on unexpected DB error."""
    asset = ImageAsset(
        project=project, role=role, sha256=hashlib.sha256(raw).hexdigest(),
        content_type=content_type, width=size[0], height=size[1],
    )
    path = f"projects/{project.pk}/{uuid.uuid4().hex}.{EXT_BY_MIME[content_type]}"
    asset.file.save(path, ContentFile(raw), save=False)
    try:
        asset.save()
    except Exception:
        asset.file.delete(save=False)
        raise
    return asset


@csrf_exempt
def projects(request):
    """GET list, POST create with multipart image and optional title."""
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        return JsonResponse({"projects": [_project_data(p) for p in PhotoProject.objects.all()[:100]]})
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется GET или POST", 405)
    upload = request.FILES.get("image")
    if upload is None:
        return _error("INVALID_IMAGE", "Передайте изображение полем image")
    title = request.POST.get("title", "Новый проект").strip() or "Новый проект"
    if len(title) > 120:
        return _error("INVALID_TITLE", "Название не должно превышать 120 символов")
    saved_asset = None
    try:
        image = read_image(upload)
        upload.seek(0)
        raw = upload.read(MAX_UPLOAD_BYTES + 1)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise InvalidImage("Файл превышает 12 МиБ")
        # The source is stored byte-for-byte; EXIF correction is applied only on read.
        with io.BytesIO(raw) as buffer:
            from PIL import Image
            with Image.open(buffer) as probe:
                content_type = MIME_BY_FORMAT[probe.format]
        with transaction.atomic():
            project = PhotoProject.objects.create(title=title)
            asset = _save_asset(project, raw, role=ImageAsset.Role.ORIGINAL,
                                content_type=content_type, size=image.size)
            saved_asset = asset
            version = ImageVersion.objects.create(project=project, asset=asset, method_id="import")
            project.current_version = version
            project.save(update_fields=["current_version", "updated_at"])
        return JsonResponse(_project_data(project, include_versions=True), status=201)
    except InvalidImage as exc:
        return _error("INVALID_IMAGE", str(exc))
    except Exception:
        if saved_asset is not None:
            saved_asset.file.delete(save=False)
        logger.exception("S20: ошибка сохранения проекта")
        return _error("PROJECT_CREATE_FAILED", "Не удалось сохранить проект", 500)


@csrf_exempt
def project_detail(request, project_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    project = get_object_or_404(PhotoProject, id=project_id)
    if request.method == "GET":
        return JsonResponse(_project_data(project, include_versions=True))
    if request.method == "DELETE":
        # Nothing under MEDIA_ROOT is public. Delete all records first, then files.
        storage = ImageAsset._meta.get_field("file").storage
        with transaction.atomic():
            # First write serializes deletion against worker commits in SQLite.
            PhotoProject.objects.filter(pk=project.pk).update(title=F("title"))
            if project.runs.filter(status__in=[EditRun.Status.PLANNED, EditRun.Status.RUNNING], base_version__isnull=False).exists():
                return _error("PROJECT_BUSY", "Сначала отмените или завершите цепочку", 409)
            paths = list(project.assets.values_list("file", flat=True))
            # PROTECT prevents accidental deletion of referenced versions.
            project.runs.all().delete()
            project.versions.update(parent=None)
            project.current_version = None
            project.save(update_fields=["current_version", "updated_at"])
            project.versions.all().delete()
            project.delete()
        for path in paths:
            try:
                storage.delete(path)
            except OSError:
                logger.warning("S20: не удалось очистить файл проекта %s", path)
        return JsonResponse({"deleted": True})
    return _error("METHOD_NOT_ALLOWED", "Требуется GET или DELETE", 405)


@csrf_exempt
def project_apply(request, project_id):
    """Create a new child without rewriting any parent. Supports branching."""
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    saved_asset = None
    try:
        data = _json_body(request)
        method_id = data.get("method_id")
        if not isinstance(method_id, str) or method_id not in REGISTRY:
            return _error("UNKNOWN_METHOD", "Неизвестный метод обработки")
        parameters = data.get("parameters", {})
        if not isinstance(parameters, dict):
            return _error("INVALID_PARAM", "Параметры должны быть объектом")
        normalized = validate_parameters(method_id, parameters)
        with transaction.atomic():
            project = get_object_or_404(PhotoProject.objects.select_for_update(), id=project_id)
            parent_id = data.get("parent_version_id") or project.current_version_id
            parent = get_object_or_404(ImageVersion.objects.select_related("asset"), id=parent_id, project=project)
            if "REFERENCE_IMAGE" in REGISTRY[method_id].input_types:
                second_id = data.get("secondary_asset_id")
                if not second_id:
                    return _error("MISSING_SECOND_IMAGE", "Выберите второй файл проекта")
                second_asset = get_object_or_404(ImageAsset, id=second_id, project=project)
                second_asset.file.open("rb")
                try:
                    second = read_image(second_asset.file, max_bytes=MAX_RESULT_BYTES)
                finally:
                    second_asset.file.close()
            else:
                second = None
            parent.asset.file.open("rb")
            try:
                image = read_image(parent.asset.file, max_bytes=MAX_RESULT_BYTES)
            finally:
                parent.asset.file.close()
            start = time.monotonic()
            result = execute(image, method_id, parameters, secondary_image=second)
            if result.mode not in ("RGB", "RGBA", "L", "LA", "P", "1"):
                result = result.convert("RGBA" if "A" in result.getbands() else "RGB")
            duration_ms = round((time.monotonic() - start) * 1000)
            # Lossless PNG preserves masks, alpha and contour overlays.
            stream = io.BytesIO()
            result.save(stream, format="PNG")
            raw = stream.getvalue()
            if len(raw) > MAX_RESULT_BYTES:
                return _error("RESULT_TOO_LARGE", "PNG больше 48 МиБ", 422)
            asset = _save_asset(project, raw, role=ImageAsset.Role.RESULT,
                                content_type="image/png", size=result.size)
            saved_asset = asset
            version = ImageVersion.objects.create(
                project=project, asset=asset, parent=parent, method_id=method_id,
                parameters=normalized, duration_ms=duration_ms,
            )
            project.current_version = version
            project.updated_at = timezone.now()
            project.save(update_fields=["current_version", "updated_at"])
        return JsonResponse({"current_version_id": str(version.id), "version": _version_data(version)}, status=201)
    except Http404:
        raise
    except InvalidImage as exc:
        return _error("INVALID_IMAGE", str(exc))
    except (InvalidParameters, UnknownMethod):
        return _error("INVALID_PARAM", "Проверьте параметры метода", 400)
    except (ValueError, TypeError, ValidationError) as exc:
        return _error("INVALID_REQUEST", str(exc))
    except Exception:
        if saved_asset is not None:
            saved_asset.file.delete(save=False)
        logger.exception("S20: ошибка создания версии")
        return _error("PROJECT_PROCESSING_FAILED", "Не удалось обработать изображение", 500)


@csrf_exempt
def project_activate(request, project_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    try:
        data = _json_body(request)
        with transaction.atomic():
            project = get_object_or_404(PhotoProject.objects.select_for_update(), id=project_id)
            version = get_object_or_404(ImageVersion, id=data.get("version_id"), project=project)
            project.current_version = version
            project.save(update_fields=["current_version", "updated_at"])
        return JsonResponse({"current_version_id": str(version.id)})
    except (ValueError, TypeError, ValidationError) as exc:
        return _error("INVALID_REQUEST", str(exc))


def project_image(request, project_id, version_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method != "GET":
        return _error("METHOD_NOT_ALLOWED", "Требуется GET", 405)
    version = get_object_or_404(ImageVersion.objects.select_related("asset"),
                                id=version_id, project_id=project_id)
    preview = request.GET.get("preview")
    if preview is not None:
        if preview not in ("256", "512", "1600"):
            return _error("INVALID_PREVIEW", "Допустимый размер preview: 256, 512, 1600")
        from PIL import Image
        try:
            with version.asset.file.open("rb") as source:
                image = read_image(source, max_bytes=MAX_RESULT_BYTES)
            image.thumbnail((int(preview), int(preview)), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            image.save(out, "PNG")
            response = HttpResponse(out.getvalue(), content_type="image/png")
        except (InvalidImage, OSError):
            return _error("INVALID_IMAGE", "Не удалось прочитать версию", 422)
    else:
        response = FileResponse(version.asset.file.open("rb"), content_type=version.asset.content_type)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Disposition"] = "inline"
    return response

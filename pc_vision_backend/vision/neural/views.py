"""S17 neural methods live under an explicit AI API, not /api/methods."""
from __future__ import annotations
import json
import logging
import time
import uuid
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET
from vision.core.image_io import read_image, as_data_uri, InvalidImage
from .models import OPERATIONS, catalog
from .inference import NeuralError, execute

log = logging.getLogger(__name__)


def error(code: str, message: str, status: int):
    return JsonResponse({'code': code, 'user_message': message, 'debug_id': str(uuid.uuid4())}, status=status)


@require_GET
def neural_status(request):
    return JsonResponse(catalog())


@csrf_exempt
def neural_process(request):
    if request.method != 'POST':
        return error('METHOD_NOT_ALLOWED', 'Требуется POST', 405)
    try:
        method_id = request.POST.get('method_id', '')
        if method_id not in OPERATIONS:
            return error('UNKNOWN_METHOD', 'Нейросетевой метод не найден', 400)
        if 'image' not in request.FILES:
            return error('INVALID_IMAGE', 'Выберите фотографию A', 400)
        raw = request.POST.get('parameters', '{}')
        if len(raw) > 4096:
            return error('INVALID_PARAM', 'Слишком много параметров', 400)
        try:
            supplied = json.loads(raw)
        except (ValueError, TypeError):
            return error('INVALID_PARAM', 'Параметры должны быть JSON-объектом', 400)
        image = read_image(request.FILES['image'])
        start = time.monotonic()
        result, metrics = execute(image, method_id, supplied)
        return JsonResponse({'method_id': method_id, 'processed': as_data_uri(result, force_png=True),
                             'metadata': metrics, 'model': OPERATIONS[method_id].model_key,
                             'duration_ms': round((time.monotonic() - start) * 1000),
                             'generative_edit': False})
    except InvalidImage as exc:
        return error('INVALID_IMAGE', str(exc), 400)
    except NeuralError as exc:
        return error(exc.code, str(exc), 503 if exc.code in ('MODEL_NOT_INSTALLED', 'RUNTIME_NOT_INSTALLED', 'MODEL_INIT_FAILED') else 422)
    except Exception:
        log.exception('S17 neural model error')
        return error('NEURAL_PROCESS_FAILED', 'Нейросетевой метод не выполнился. Проверьте ONNX Runtime и логи Django', 500)

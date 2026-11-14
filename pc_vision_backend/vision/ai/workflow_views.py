"""S16 signed multi-step REST protocol: plan, approve, advance one step."""
from __future__ import annotations

import hashlib
import logging

from asgiref.sync import async_to_sync
from django.core import signing
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from vision.ai.agent import AgentError
from vision.ai.agent_views import _failure, _image, _error
from vision.ai.workflow import plan_workflow, run_workflow_step, WORKFLOW_METHODS, MAX_STEPS
from vision.core.registry import REGISTRY, validate_parameters

SALT = 'pcvision.s16.workflow.chain.v1'
TTL = 15 * 60
logger = logging.getLogger(__name__)


def _token(payload: dict) -> str:
    return signing.dumps(payload, salt=SALT, compress=True)


def _unpack(token: str) -> dict:
    if not isinstance(token, str) or not 0 < len(token) <= 16000:
        raise AgentError('INVALID_PLAN', 'План отсутствует или слишком велик')
    try:
        payload = signing.loads(token, salt=SALT, max_age=TTL)
    except signing.SignatureExpired as exc:
        raise AgentError('PLAN_EXPIRED', 'Время работы плана истекло. Создайте новый план') from exc
    except signing.BadSignature as exc:
        raise AgentError('INVALID_PLAN', 'Подпись цепочки недействительна') from exc
    if not isinstance(payload, dict) or payload.get('version') != 1:
        raise AgentError('INVALID_PLAN', 'Недопустимая версия плана')
    steps = payload.get('steps')
    index = payload.get('index')
    if not isinstance(steps, list) or not 2 <= len(steps) <= MAX_STEPS or type(index) is not int or not 0 <= index < len(steps):
        raise AgentError('INVALID_PLAN', 'Недопустимая последовательность обработки')
    for step in steps:
        if not isinstance(step, dict) or step.get('method_id') not in WORKFLOW_METHODS:
            raise AgentError('INVALID_PLAN', 'В плане запрещённый метод')
        mid = step['method_id']
        if step.get('tool_name') != f'cv_{mid}' or not isinstance(step.get('parameters'), dict):
            raise AgentError('INVALID_PLAN', 'Несогласованные данные инструмента')
        try:
            validate_parameters(mid, step['parameters'])
        except (ValueError, TypeError) as exc:
            raise AgentError('INVALID_PLAN', 'Параметры плана недействительны') from exc
    if not isinstance(payload.get('image_digest'), str) or len(payload['image_digest']) != 64:
        raise AgentError('INVALID_PLAN', 'Нет контрольной суммы текущего изображения')
    if not isinstance(payload.get('task'), str) or len(payload['task']) > 600:
        raise AgentError('INVALID_PLAN', 'Недопустимая задача')
    return payload


@csrf_exempt
def workflow_plan(request):
    if request.method != 'POST':
        return _error('METHOD_NOT_ALLOWED', 'Требуется POST', 405)
    try:
        image, digest = _image(request, 'image', required=True)
        if request.FILES.get('reference_image') is not None:
            raise AgentError('INVALID_PARAM', 'Многошаговое улучшение сейчас работает только с фотографией A')
        result = async_to_sync(plan_workflow)(request.POST.get('prompt', ''), image)
        payload = {'version': 1, 'index': 0, 'steps': result['steps'],
                   'task': result['task'], 'image_digest': digest}
        return JsonResponse({'plan_token': _token(payload), 'steps': result['steps'],
                             'total_steps': len(result['steps']), 'expires_in_seconds': TTL,
                             'requires_confirmation': True, 'executed_tools': [],
                             'working_size': result['working_size'],
                             'downscaled': result['downscaled']})
    except Exception as exc:
        return _failure(exc)


@csrf_exempt
def workflow_step(request):
    if request.method != 'POST':
        return _error('METHOD_NOT_ALLOWED', 'Требуется POST', 405)
    try:
        payload = _unpack(request.POST.get('plan_token', ''))
        if request.FILES.get('reference_image') is not None:
            raise AgentError('INVALID_PARAM', 'Для цепочки требуется только текущая фотография A')
        image, digest = _image(request, 'image', required=True)
        if digest != payload['image_digest']:
            raise AgentError('IMAGE_CHANGED', 'Изображение изменилось после подтверждения предыдущего шага')
        index = payload['index']
        outcome = async_to_sync(run_workflow_step)(payload, index, image)
        next_token = None
        if outcome['accepted'] and index + 1 < len(payload['steps']):
            # Exact output bytes returned to Android are the only valid next input.
            from vision.ai.workflow import _decode_image_data
            raw, _, _ = _decode_image_data(outcome['result_image'])
            next_payload = {**payload, 'index': index + 1,
                            'image_digest': hashlib.sha256(raw).hexdigest()}
            next_token = _token(next_payload)
        # Don't expose signed internal metadata: the DTO contains just public data.
        return JsonResponse({**outcome, 'next_token': next_token,
                             'next_step_index': index + 1 if next_token else None,
                             'requires_confirmation': bool(next_token),
                             'executed_tools': [outcome['tool_name']]})
    except Exception as exc:
        return _failure(exc)

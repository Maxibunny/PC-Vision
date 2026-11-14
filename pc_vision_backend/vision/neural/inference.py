"""S17 ONNX inference. CPU models must be installed with installer.py first.

This is *not* a generative image-edit service. No inference is performed by
morphology/resize stand-ins if a pretrained ONNX model is unavailable.
"""
from __future__ import annotations

from functools import lru_cache
from threading import Lock

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .models import MODEL_SPECS, OPERATIONS, file_is_verified, model_dir


class NeuralError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


# Serializes inference on CPU for this educational single-process development server.
INFERENCE_LOCK = Lock()


def validate(method_id: str, params: dict | None, size: tuple[int, int]) -> dict:
    op = OPERATIONS.get(method_id)
    if op is None:
        raise NeuralError('UNKNOWN_METHOD', 'Нейросетевой метод не найден')
    if not all(isinstance(x, int) and x > 0 for x in size):
        raise NeuralError('INVALID_IMAGE', 'Размер изображения некорректен')
    if size[0] * size[1] > op.max_pixels:
        raise NeuralError('IMAGE_TOO_LARGE', f'{op.name_ru}: максимум {op.max_pixels:,} пикселей. Уменьшите фото')
    supplied = params or {}
    if not isinstance(supplied, dict):
        raise NeuralError('INVALID_PARAM', 'Параметры должны быть JSON-объектом')
    allowed = {p['key'] for p in op.parameters}
    if any(key not in allowed for key in supplied):
        raise NeuralError('INVALID_PARAM', 'Неизвестный параметр нейросетевого метода')
    result = {}
    for p in op.parameters:
        raw = supplied.get(p['key'], p['default'])
        typ = p['type']
        if isinstance(raw, bool):
            raise NeuralError('INVALID_PARAM', f'{p["key"]}: ожидается число')
        try:
            if typ == 'integer':
                if isinstance(raw, str) and not raw.strip().lstrip('-').isdigit():
                    raise ValueError
                val = int(raw)
                if isinstance(raw, float) and not raw.is_integer():
                    raise ValueError
            else:
                val = float(raw)
        except (TypeError, ValueError, OverflowError) as exc:
            raise NeuralError('INVALID_PARAM', f'{p["key"]}: ожидается число') from exc
        if not np.isfinite(val) or not (p['min'] <= val <= p['max']):
            raise NeuralError('INVALID_PARAM', f'{p["key"]}: вне разрешённого диапазона')
        result[p['key']] = val
    return result


@lru_cache(maxsize=3)
def _session(key: str):
    spec = MODEL_SPECS[key]
    if not file_is_verified(spec):
        raise NeuralError('MODEL_NOT_INSTALLED',
                          f'Нет проверенных весов {spec.title}; запустите 11_SETUP_NEURAL_MODELS.cmd')
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise NeuralError('RUNTIME_NOT_INSTALLED', 'Установите onnxruntime через 11_SETUP_NEURAL_MODELS.cmd') from exc
    try:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        return ort.InferenceSession(str(model_dir() / spec.filename),
                                    sess_options=options, providers=['CPUExecutionProvider'])
    except Exception as exc:
        raise NeuralError('MODEL_INIT_FAILED', f'Не удалось запустить ONNX-модель {spec.title}') from exc


def _model_input(session, array: np.ndarray, output_names=None):
    return session.run(output_names, {session.get_inputs()[0].name: array})


def _ssd_output_names(session) -> list[str]:
    """Request SSD tensors by their *semantic names*, not ONNX graph order.

    Model Zoo documents: num_detections, detection_boxes, detection_scores,
    detection_classes. onnxruntime.run(None, ...) is allowed to return a
    different order, particularly with quantized exported graphs.
    """
    expected = ('num_detections', 'detection_boxes',
                'detection_scores', 'detection_classes')
    actual = [item.name for item in session.get_outputs()]
    requested = []
    for key in expected:
        matches = [name for name in actual
                   if name == key or name.startswith(key + ':')]
        if len(matches) != 1:
            raise NeuralError(
                'MODEL_OUTPUT_INVALID',
                f'SSD: выход {key} не найден однозначно. ' 
                f'Выходы модели: {actual}. Проверьте версию ONNX-весов',
            )
        requested.append(matches[0])
    return requested


def _ssd_detections(outputs) -> tuple[int, np.ndarray, np.ndarray, np.ndarray]:
    """Validate the count against usable detections, not padded array lengths."""
    if len(outputs) != 4:
        raise NeuralError('MODEL_OUTPUT_INVALID',
                          f'SSD: ожидалось 4 выхода, получено {len(outputs)}')
    try:
        count = np.asarray(outputs[0], dtype=np.float64).reshape(-1)
        raw_boxes = np.asarray(outputs[1], dtype=np.float64)
        scores = np.asarray(outputs[2], dtype=np.float64).reshape(-1)
        classes = np.asarray(outputs[3], dtype=np.float64).reshape(-1)
        if count.size != 1 or raw_boxes.size % 4 or raw_boxes.ndim not in (2, 3):
            raise ValueError('неверная размерность массива')
        boxes = raw_boxes.reshape(-1, 4)
    except (ValueError, TypeError, OverflowError) as exc:
        shapes = [list(np.shape(output)) for output in outputs]
        raise NeuralError('MODEL_OUTPUT_INVALID',
                          f'SSD: неверные формы выходов {shapes}') from exc
    actual_count = float(count[0])
    if not np.isfinite(actual_count) or actual_count < 0 or abs(actual_count - round(actual_count)) > 1e-3:
        raise NeuralError('MODEL_OUTPUT_INVALID',
                          f'SSD: некорректное число детекций {actual_count}')
    n = int(round(actual_count))
    if n > min(len(boxes), len(scores), len(classes)):
        raise NeuralError('MODEL_OUTPUT_INVALID',
                          f'SSD: число детекций {n} превышает размеры ' 
                          f'boxes={len(boxes)}, scores={len(scores)}, classes={len(classes)}')
    # ONNX may pad each output to different capacities; only the first n
    # entries are semantically valid. No strict equality for padded tails.
    return n, boxes, scores, classes


def _detect(image: Image.Image, params: dict):
    # ModelZoo SSD-MobileNetV1 expects 1×H×W×3 RGB uint8, returns COCO boxes
    # as [top, left, bottom, right] fractions, scores and numeric class IDs.
    source = image.convert('RGB')
    scaled = source.copy()
    scaled.thumbnail((512, 512), Image.Resampling.BILINEAR)
    pixels = np.asarray(scaled, dtype=np.uint8)[None, :, :, :]
    session = _session('ssd')
    outputs = _model_input(session, pixels, _ssd_output_names(session))
    n, boxes, scores, classes = _ssd_detections(outputs)
    annotated = source.copy()
    draw = ImageDraw.Draw(annotated)
    retained = []
    for i in np.argsort(-scores[:n]):
        if len(retained) >= params['max_objects']:
            break
        score = float(scores[i])
        box = boxes[i]
        if not np.isfinite(score) or score < params['confidence'] or not np.isfinite(box).all():
            continue
        top, left, bottom, right = np.clip(box, 0, 1)
        x1 = int(left * source.width)
        y1 = int(top * source.height)
        x2 = int(right * source.width)
        y2 = int(bottom * source.height)
        if x2 <= x1 or y2 <= y1:
            continue
        if not np.isfinite(classes[i]):
            continue
        class_id = int(classes[i])
        draw.rectangle((x1, y1, x2, y2), outline=(255, 66, 44), width=max(2, source.width // 200))
        draw.text((x1, max(0, y1 - 13)), f'#{class_id} {score:.2f}', fill=(255, 66, 44))
        retained.append({'class_id': class_id, 'confidence': round(score, 4),
                         'box_xyxy': [x1, y1, x2, y2]})
    return annotated, {'objects': retained, 'object_count': len(retained),
                       'note': 'Индексы классов модели без непроверенного перевода в названия'}


def _saliency(image: Image.Image):
    rgba = image.convert('RGBA')
    thumbnail = rgba.convert('RGB').resize((320, 320), Image.Resampling.BILINEAR)
    x = np.asarray(thumbnail, dtype=np.float32) / 255.0
    x = (x - np.array([.485, .456, .406], dtype=np.float32)) / np.array([.229, .224, .225], dtype=np.float32)
    tensor = np.transpose(x, (2, 0, 1))[None].astype(np.float32)
    outputs = _model_input(_session('u2netp'), tensor)
    mask = np.asarray(outputs[0], dtype=np.float32).squeeze()
    if mask.ndim != 2:
        raise NeuralError('MODEL_OUTPUT_INVALID', 'U²-Net вернула неверную форму маски')
    if not np.isfinite(mask).all():
        raise NeuralError('MODEL_OUTPUT_INVALID', 'U²-Net вернула нечисловые значения')
    min_v, max_v = float(mask.min()), float(mask.max())
    scaled = np.clip((mask - min_v) / max(max_v - min_v, 1e-6), 0, 1)
    result = Image.fromarray(np.round(scaled * 255).astype(np.uint8), 'L')
    return result.resize(image.size, Image.Resampling.BILINEAR)


def _background(image: Image.Image, params: dict):
    mask = _saliency(image)
    if params['edge_softness'] > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(params['edge_softness']))
    source = image.convert('RGBA')
    alpha = np.asarray(source.getchannel('A'), dtype=np.float32) / 255
    model_alpha = np.asarray(mask, dtype=np.float32) / 255
    final_alpha = Image.fromarray(np.round(alpha * model_alpha * 255).astype(np.uint8), 'L')
    source.putalpha(final_alpha)
    return source, {'alpha_min': int(final_alpha.getextrema()[0]), 'alpha_max': int(final_alpha.getextrema()[1])}


# The pinned ONNX Model Zoo sub-pixel CNN has a *fixed* 224×224 luma
# input and produces 672×672. No direct inference on arbitrary H×W works.
_SR_TILE = 224
_SR_CONTEXT = 24
_SR_CORE = _SR_TILE - 2 * _SR_CONTEXT
_SR_SCALE = 3


def _superresolution_luma(luminance: np.ndarray, session) -> np.ndarray:
    """Run fixed-shape super-resolution with context-overlapped tiles.

    Each 224×224 input contains a 24-pixel context around a 176×176
    output region. At the image border, the input is extended by edge
    replication; *no resizing* of the source occurs. Cropping the context
    avoids stitching together patches with unreliable border predictions.
    """
    height, width = luminance.shape
    if height <= 0 or width <= 0:
        raise NeuralError('INVALID_IMAGE', 'Пустое изображение')
    output = np.empty((height * _SR_SCALE, width * _SR_SCALE), dtype=np.float32)
    for top in range(0, height, _SR_CORE):
        rows = np.clip(np.arange(top - _SR_CONTEXT,
                                 top - _SR_CONTEXT + _SR_TILE), 0, height - 1)
        crop_height = min(_SR_CORE, height - top)
        for left in range(0, width, _SR_CORE):
            cols = np.clip(np.arange(left - _SR_CONTEXT,
                                     left - _SR_CONTEXT + _SR_TILE), 0, width - 1)
            crop_width = min(_SR_CORE, width - left)
            patch = np.ascontiguousarray(luminance[np.ix_(rows, cols)], dtype=np.float32)
            tensor = patch[None, None, :, :]
            try:
                prediction = np.asarray(_model_input(session, tensor)[0])
            except (IndexError, TypeError, ValueError) as exc:
                raise NeuralError('MODEL_OUTPUT_INVALID',
                                  'Super Resolution не вернула выходное изображение') from exc
            # Refuse incompatible model outputs instead of silently stretching.
            if prediction.shape != (1, 1, _SR_TILE * _SR_SCALE, _SR_TILE * _SR_SCALE):
                raise NeuralError('MODEL_OUTPUT_INVALID',
                                  f'Super Resolution: ожидался выход 1×1×672×672, '
                                  f'получен {list(prediction.shape)}')
            if not np.isfinite(prediction).all():
                raise NeuralError('MODEL_OUTPUT_INVALID',
                                  'Super Resolution вернула некорректные пиксели')
            y0 = _SR_CONTEXT * _SR_SCALE
            x0 = _SR_CONTEXT * _SR_SCALE
            output[top * _SR_SCALE:(top + crop_height) * _SR_SCALE,
                   left * _SR_SCALE:(left + crop_width) * _SR_SCALE] = (
                prediction[0, 0, y0:y0 + crop_height * _SR_SCALE,
                           x0:x0 + crop_width * _SR_SCALE])
    return output


def _superresolution(image: Image.Image):
    rgba = image.convert('RGBA')
    y, cb, cr = rgba.convert('RGB').convert('YCbCr').split()
    luminance = np.asarray(y, dtype=np.float32) / 255.0
    up = _superresolution_luma(luminance, _session('sr'))
    luma = Image.fromarray(np.clip(np.round(up * 255), 0, 255).astype(np.uint8), 'L')
    size = luma.size
    output = Image.merge('YCbCr', (luma, cb.resize(size, Image.Resampling.BICUBIC),
                                   cr.resize(size, Image.Resampling.BICUBIC))).convert('RGB')
    if 'A' in image.getbands():
        output = output.convert('RGBA')
        output.putalpha(rgba.getchannel('A').resize(size, Image.Resampling.BICUBIC))
    return output, {'scale': 3, 'size': list(output.size),
                    'model_tile_size': _SR_TILE, 'tile_context_px': _SR_CONTEXT}


def execute(image: Image.Image, method_id: str, parameters: dict | None = None):
    if method_id not in OPERATIONS:
        raise NeuralError('UNKNOWN_METHOD', 'Нейросетевой метод не найден')
    verified = validate(method_id, parameters, image.size)
    # This lock intentionally serializes CPU inference to bound peak memory.
    with INFERENCE_LOCK:
        if method_id == 'ai_object_detection':
            return _detect(image, verified)
        if method_id == 'ai_saliency_segmentation':
            mask = _saliency(image)
            threshold = int(round(verified['threshold'] * 255))
            bw = mask.point(lambda v: 255 if v >= threshold else 0)
            return bw, {'mask_coverage_percent': round(np.asarray(bw).mean() / 255 * 100, 2)}
        if method_id == 'ai_background_removal':
            return _background(image, verified)
        return _superresolution(image)

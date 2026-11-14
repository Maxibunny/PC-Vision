"""Pinned model catalog. Never download weights in a web request.

The source, license and SHA-256 are fixed so users can audit which model is run.
No model is reported as runnable until its file AND onnxruntime are available.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import importlib.util
import os


@dataclass(frozen=True)
class ModelSpec:
    key: str
    title: str
    filename: str
    url: str
    sha256: str
    license: str
    source: str
    description: str
    limitations: str
    size_bytes: int


MODEL_SPECS = {
    'ssd': ModelSpec(
        'ssd', 'SSD-MobileNetV1-12 INT8', 'ssd_mobilenet_v1_12-int8.onnx',
        'https://huggingface.co/onnxmodelzoo/ssd_mobilenet_v1_12-int8/resolve/929618539097dbeb779c13aed75dfe346d016d48/ssd_mobilenet_v1_12-int8.onnx',
        '2b79e6a7fb1ec6a33f332b9b10d82d9de4b7b49dcd26b5946921bb356895c954',
        'Apache-2.0', 'https://huggingface.co/onnxmodelzoo/ssd_mobilenet_v1_12-int8',
        'Нейросетевой детектор объектов, обученный на COCO; возвращает рамки и оценки уверенности.',
        'Может пропускать объекты; классы показаны числовыми индексами модели. CPU, около 9,5 МБ весов.',
        9540000),
    'u2netp': ModelSpec(
        'u2netp', 'U²-Net-small / U2NetP', 'u2netp.onnx',
        'https://huggingface.co/nfa04/u2netp-onnx/resolve/main/u2netp.onnx',
        '309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8',
        'Apache-2.0', 'https://huggingface.co/nfa04/u2netp-onnx',
        'Сегментация наиболее заметного объекта и создание альфа-маски.',
        'Не является семантической или экземплярной сегментацией. Сложный фон и тонкие волосы могут давать ошибки. CPU, около 4,6 МБ.',
        4574861),
    'sr': ModelSpec(
        'sr', 'Sub-Pixel CNN / Super Resolution ×3', 'super-resolution-10.onnx',
        'https://huggingface.co/onnxmodelzoo/super-resolution-10/resolve/395472c4b6b92f788357237983d83fd913cfe7e3/super-resolution-10.onnx',
        '85f36ff88cc504a24af5e0602148bc56a8aa09a58eca8c0da2756f3e8186035e',
        'Apache-2.0', 'https://huggingface.co/onnxmodelzoo/super-resolution-10',
        'Нейросетевое увеличение яркостного канала ×3, цветовые компоненты масштабируются Bicubic.',
        'Не восстанавливает доказуемо точные детали. Вход не более 512×512; выход ×3 по сторонам. CPU, около 240 КБ.',
        240078),
}


@dataclass(frozen=True)
class OperationSpec:
    method_id: str
    name_ru: str
    model_key: str
    category: str
    description: str
    limitations: str
    max_pixels: int
    parameters: tuple[dict, ...]
    type: str = 'AI_TRANSFORM'


def float_param(key, title, default, low, high, step):
    return {'key': key, 'name_ru': title, 'type': 'float', 'default': default,
            'min': low, 'max': high, 'step': step}


def int_param(key, title, default, low, high):
    return {'key': key, 'name_ru': title, 'type': 'integer', 'default': default,
            'min': low, 'max': high, 'step': 1}


OPERATIONS = {
    'ai_object_detection': OperationSpec(
        'ai_object_detection', 'Нейросеть: обнаружение объектов', 'ssd', 'AI · Объекты',
        'SSD-MobileNet выделяет прямоугольники объектов, показывает их оценки и индексы классов.',
        'Обнаружение зависит от ракурса и категорий COCO. Не предназначено для безопасностных решений.',
        1_500_000, (float_param('confidence', 'Минимальная уверенность', .45, .05, .95, .05),
                    int_param('max_objects', 'Максимум объектов', 20, 1, 50)), type='AI_ANALYSIS'),
    'ai_saliency_segmentation': OperationSpec(
        'ai_saliency_segmentation', 'Нейросеть: маска объекта', 'u2netp', 'AI · Сегментация',
        'U²-Net-small выделяет главный заметный объект на чёрно-белой маске.',
        'Выделяет salient object, а не семантические классы; для сложных сцен возможна неточная маска.',
        2_000_000, (float_param('threshold', 'Порог маски', .5, .05, .95, .05),), type='AI_ANALYSIS'),
    'ai_background_removal': OperationSpec(
        'ai_background_removal', 'Нейросеть: удалить фон', 'u2netp', 'AI · Фон',
        'U²-Net-small формирует PNG с прозрачным фоном на основе вероятности объекта.',
        'Результат приблизительный; не гарантируется сохранение всех мелких деталей и волос.',
        2_000_000, (float_param('edge_softness', 'Смягчение маски (px)', 1.0, 0, 5, .5),), type='AI_TRANSFORM'),
    'ai_super_resolution': OperationSpec(
        'ai_super_resolution', 'Нейросеть: увеличить ×3', 'sr', 'AI · Масштаб',
        'Sub-Pixel CNN ×3 по Y-каналу; цветовые компоненты увеличиваются Bicubic.',
        'Не использовать для измерения объектов; модель может придумывать правдоподобные детали.',
        512 * 512, (), type='AI_TRANSFORM'),
}


def model_dir() -> Path:
    # Configuration controls only local storage, not an arbitrary remote source.
    return Path(os.environ.get('PCVISION_NEURAL_MODEL_DIR',
                               str(Path(__file__).resolve().parents[2] / 'neural_models'))).expanduser().resolve()


def file_is_verified(spec: ModelSpec) -> bool:
    path = model_dir() / spec.filename
    if not path.is_file() or path.stat().st_size <= 1000:
        return False
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest() == spec.sha256


def catalog() -> dict:
    runtime = importlib.util.find_spec('onnxruntime') is not None
    checked = {key: file_is_verified(spec) for key, spec in MODEL_SPECS.items()}
    return {'runtime_available': runtime,
            'ready_count': sum(runtime and checked[operation.model_key] for operation in OPERATIONS.values()),
            'operations': [
                {'method_id': operation.method_id, 'name_ru': operation.name_ru,
                 'category': operation.category, 'description_ru': operation.description,
                 'limitations': operation.limitations, 'type': operation.type,
                 'max_pixels': operation.max_pixels, 'parameters': list(operation.parameters),
                 'model': MODEL_SPECS[operation.model_key].title,
                 'model_source': MODEL_SPECS[operation.model_key].source,
                 'license': MODEL_SPECS[operation.model_key].license,
                 'model_installed': checked[operation.model_key],
                 'ready': bool(runtime and checked[operation.model_key]),
                 'hardware': 'CPU; GPU необязателен. Для обработки желательно от 4 ГБ свободной RAM.',
                 'setup': '11_SETUP_NEURAL_MODELS.cmd'}
                for operation in OPERATIONS.values()]}

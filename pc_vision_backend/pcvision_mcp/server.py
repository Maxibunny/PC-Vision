"""S12 FastMCP tools (standalone `fastmcp` package, not `mcp.server.fastmcp`).

No arbitrary file paths, network URLs or shell commands are exposed.
This POC is deliberately localhost-only and unauthenticated: do not publish it.
"""
from __future__ import annotations

import argparse
import base64

from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image as MCPImage

from fastmcp import FastMCP

from .service import MCPService
from .generated_tools import register_generated_tools

mcp = FastMCP("PCVisionTools", instructions=(
    "Локальные инструменты компьютерного зрения PC Vision. "
    "Сначала загрузите PNG/JPEG/WebP через ingest_image, получите image_id; "
    "затем примените инструмент и получите result_id. "
    "Все методы доступны как отдельные cv_<method_id> tools; "
    "get_method сообщает реальные ограничения и пресеты. "
    "Каталог методов и ограничения проверяются на сервере. "
    "Не использовать Canny как улучшение естественной фотографии."
))


def _service() -> MCPService:
    return MCPService()


@mcp.tool()
def list_methods(category: str = "") -> dict:
    """Список CV-методов и их категорий для выбора подходящего инструмента.

    category: необязательная точная категория, как в каталоге Android.
    Возвращает method_id, название, входы и тип результата; детали — get_method.
    """
    return _service().list_methods(category)


@mcp.tool()
def get_method(method_id: str) -> dict:
    """Описание метода: назначение, параметры, JSON Schema, ограничения и пресеты.

    method_id: идентификатор из list_methods; не имя файла и не код Python.
    """
    return _service().get_method(method_id)


@mcp.tool()
def ingest_image(image_base64: str, mime_type: str, sha256: str = "", pipeline: bool = False) -> dict:
    """Передать реальное изображение через MCP и получить image_id.

    image_base64: чистая base64-строка без data: префикса, не более 4 МиБ декодированных данных.
    mime_type: image/png, image/jpeg либо image/webp; максимум 2 млн пикселей.
    sha256: необязательный контрольный SHA-256 исходных бинарных данных (hex).
    pipeline: сохранять результат цепочки без потерь (PNG), временный объект.
    Файл остаётся локальным; сервер не принимает URL и пути пользователя.
    """
    return _service().ingest_image(image_base64, mime_type, sha256, pipeline)


@mcp.tool()
def get_image_info(image_id: str) -> dict:
    """Метаданные сохранённого оригинала/результата по UUID, без передачи файла."""
    return _service().get_image_info(image_id)


@mcp.tool()
def get_result_image(image_id: str) -> dict:
    """Получить MIME + base64 результата для небольших изображений (до 4 МиБ).

    Для больших результатов используйте только result_id и будущий потоковый экспорт S13.
    """
    return _service().get_result_image(image_id)


@mcp.tool()
def get_result_preview(image_id: str) -> MCPImage:
    """Отдать небольшой результат как настоящий MCP ImageContent для мультимодального клиента.

    image_id: UUID результата. Поддерживаются PNG/JPEG/WebP до 4 МиБ.
    Это демонстрация передачи картинки именно через протокол MCP.
    """
    result = _service().get_result_image(image_id)
    if not result["ok"]:
        raise ToolError(result["error"]["message"])
    image = result["image"]
    return MCPImage(data=base64.b64decode(image["image_base64"]),
                    format=image["mime_type"].split("/")[1])


@mcp.tool()
def apply_cv_method(image_id: str, method_id: str, parameters: dict | None = None,
                    reference_image_id: str = "") -> dict:
    """Универсальный вызов одного из реализованных CV-методов через общее ядро.

    image_id: UUID ранее загруженной фотографии A.
    method_id: метод из list_methods (параметры проверяет общий реестр).
    parameters: объект JSON с ключами из get_method; {} для значений по умолчанию.
    reference_image_id: UUID фотографии B для методов сопоставления.
    Возвращает result_id и метаданные, а не массив пикселей в JSON.
    """
    return _service().apply_method(image_id, method_id, parameters, reference_image_id)


@mcp.tool()
def cv_blur(image_id: str, radius: float = 2.0) -> dict:
    """Простое гауссово размытие: сгладить мелкие детали, фон и высокочастотный шум.

    radius: радиус 0–25 px; 0 сохраняет исходное изображение.
    Не применять для сохранения чётких границ и восстановления утраченных деталей.
    Пример: «Слегка размыть фотографию» → cv_blur(image_id, radius=1.5).
    """
    return _service().apply_method(image_id, "blur", {"radius": radius})


@mcp.tool()
def cv_canny_edges(image_id: str, low_threshold: int = 70,
                   high_threshold: int = 150, blur_size: int = 3) -> dict:
    """Поиск контуров Canny: получить бинарную карту границ объектов.

    low_threshold: нижний порог (0–254), high_threshold: верхний (1–255);
    нижний должен быть меньше верхнего; blur_size: нечётный 1–9.
    Не применять как фотоулучшение: результат — карта контуров.
    Пример: «Выделить края предметов» → cv_canny_edges(image_id).
    """
    return _service().apply_method(image_id, "canny_edges", {
        "low_threshold": low_threshold, "high_threshold": high_threshold,
        "blur_size": blur_size,
    })


@mcp.tool()
def cv_gray_world(image_id: str, strength: float = 1.0,
                  max_gain: float = 3.0) -> dict:
    """Автоматический баланс белого «Серый мир» для ослабления цветового оттенка.

    strength: 0–1, max_gain: допустимое усиление 1–10.
    Не выбирать при сценах с явно доминирующим цветом без нейтральных объектов.
    Пример: «Уменьшить зеленоватый оттенок» → cv_gray_world(image_id, strength=0.8).
    """
    return _service().apply_method(image_id, "gray_world", {
        "gray_world_strength": strength, "gray_world_max_gain": max_gain,
    })


@mcp.tool()
def cv_gaussian_filter(image_id: str, kernel_size: int = 7,
                       sigma: float = 1.5, strength: float = 1.0) -> dict:
    """Точное гауссово сглаживание с контролем размера ядра и σ.

    kernel_size: нечётный размер 3–31; sigma: 0.1–10 px;
    strength: 0–1, доля фильтрованного результата.
    Пример: «Подавить мелкий шум, смешать с исходником» → cv_gaussian_filter(image_id, 5, 1.1, 0.7).
    """
    return _service().apply_method(image_id, "gaussian_filter", {
        "kernel_size": kernel_size, "sigma": sigma, "strength": strength,
    })


# S13: 113 generated typed wrappers + the 4 compatibility tools above = 117 CV tools.
register_generated_tools(mcp)


# S17: optional ONNX-based AI tools, distinct from 117 traditional CV transforms.
# Tools advertise their model dependency; list_neural_models reports actual readiness.
@mcp.tool()
def list_neural_models() -> dict:
    """List S17 ONNX neural tools, runtime availability, license and model provenance."""
    return _service().list_neural_models()


@mcp.tool()
def ai_object_detection(image_id: str, confidence: float = 0.45,
                        max_objects: int = 20) -> dict:
    """SSD-MobileNet detection with class IDs and bounding boxes; requires model weights."""
    return _service().apply_neural(image_id, "ai_object_detection", {
        "confidence": confidence, "max_objects": max_objects})


@mcp.tool()
def ai_saliency_segmentation(image_id: str, threshold: float = 0.5) -> dict:
    """U²-Net-small foreground saliency mask; not per-class semantic segmentation."""
    return _service().apply_neural(image_id, "ai_saliency_segmentation", {"threshold": threshold})


@mcp.tool()
def ai_background_removal(image_id: str, edge_softness: float = 1.0) -> dict:
    """U²-Net-small alpha PNG foreground, requires installed verified ONNX model."""
    return _service().apply_neural(image_id, "ai_background_removal", {
        "edge_softness": edge_softness})


@mcp.tool()
def ai_super_resolution(image_id: str) -> dict:
    """Sub-Pixel CNN x3 on Y luminance; color interpolation Bicubic; input max 512x512."""
    return _service().apply_neural(image_id, "ai_super_resolution", {})


@mcp.resource("pcvision://images/{image_id}")
def image_metadata_resource(image_id: str) -> str:
    """Read-only metadata for a stored image; use get_result_image for bytes."""
    import json
    return json.dumps(_service().get_image_info(image_id), ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="PC Vision MCP S12 (localhost / stdio)")
    parser.add_argument("--stdio", action="store_true", help="client starts this process via stdio")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.stdio:
        mcp.run(transport="stdio")
    else:
        if not (1024 <= args.port <= 65535):
            parser.error("Port must be between 1024 and 65535")
        mcp.run(transport="http", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()

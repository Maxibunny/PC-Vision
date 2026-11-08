"""Каталог фактически реализованных CV-методов и их параметров.

Реализация алгоритма живёт в vision.methods. Описание используется API,
Android и впоследствии MCP без копирования формул и ограничений.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable, Literal

from pydantic import ConfigDict, Field, ValidationError, create_model

from vision.methods import (
    blur, color_correction, flip_horizontal, gamma_correction, gray_world,
    grayscale_average, grayscale_weighted, linear_contrast,
)
from vision.methods import geometry


@dataclass(frozen=True)
class Parameter:
    key: str
    name_ru: str
    type: str
    default: Any
    description_ru: str = ""
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    choices: tuple[str, ...] = ()

    def as_dict(self):
        value = {
            "key": self.key, "name_ru": self.name_ru, "type": self.type,
            "default": self.default, "description_ru": self.description_ru,
        }
        if self.minimum is not None:
            value["min"] = self.minimum
        if self.maximum is not None:
            value["max"] = self.maximum
        if self.step is not None:
            value["step"] = self.step
        if self.choices:
            value["choices"] = list(self.choices)
        return value


@dataclass(frozen=True)
class Method:
    method_id: str
    name_ru: str
    description_ru: str
    category: str
    apply: Callable
    parameters: tuple[Parameter, ...] = ()
    version: str = "1.0"
    result_type: str = "IMAGE"

    def as_dict(self):
        return {
            "method_id": self.method_id,
            "name_ru": self.name_ru,
            "description_ru": self.description_ru,
            "category": self.category,
            "version": self.version,
            "input_types": ["IMAGE"],
            "output_types": [self.result_type],
            "parameters": [p.as_dict() for p in self.parameters],
            "json_schema": parameter_model(self.method_id).model_json_schema(),
            "mcp_available": False,  # S12–S13: не показываем несуществующие tools
        }


def f(key, name, default, minimum, maximum, step=0.01, description=""):
    return Parameter(key, name, "float", default, description, minimum, maximum, step)


def integer(key, name, default, minimum, maximum, step=1):
    return Parameter(key, name, "integer", default, "", minimum, maximum, step)


def boolean(key, name, default=False):
    return Parameter(key, name, "boolean", default)


def select(key, name, default, choices):
    return Parameter(key, name, "enum", default, choices=tuple(choices))


def string(key, name, default, description=""):
    return Parameter(key, name, "string", default, description)


METHODS = (
    Method("flip_horizontal", "Отразить горизонтально", "Зеркальное отражение слева направо", "Отражения", flip_horizontal.apply),
    Method("flip_vertical", "Отразить вертикально", "Отражение сверху вниз", "Отражения", geometry.flip_vertical),
    Method("rotate_90", "Повернуть на 90°", "Поворот на 90° против часовой стрелки", "Геометрия", geometry.rotate_90),
    Method("rotate_180", "Повернуть на 180°", "Поворот изображения на 180°", "Геометрия", geometry.rotate_180),
    Method("rotate_270", "Повернуть на 270°", "Поворот на 270° против часовой стрелки", "Геометрия", geometry.rotate_270),
    Method("rotate_custom", "Произвольный поворот", "Поворот с расширением полотна, фон чёрный", "Геометрия", geometry.rotate_custom, (
        f("angle", "Угол, градусы", 0.0, -180.0, 180.0, 1.0),
    )),
    Method("resize", "Изменить размер", "Новый размер в пикселях, масштабирование LANCZOS", "Геометрия", geometry.resize, (
        integer("width", "Ширина, px", 640, 1, 4096),
        integer("height", "Высота, px", 480, 1, 4096),
    )),
    Method("crop", "Кадрирование", "Обрезка по границам в процентах исходного изображения", "Геометрия", geometry.crop_percent, (
        f("left", "Левая граница, %", 0, 0, 99, 1),
        f("top", "Верхняя граница, %", 0, 0, 99, 1),
        f("right", "Правая граница, %", 100, 1, 100, 1),
        f("bottom", "Нижняя граница, %", 100, 1, 100, 1),
    )),
    Method("center_crop", "Центральная обрезка", "Центральный фрагмент с заданным соотношением сторон", "Геометрия", geometry.center_crop, (
        f("aspect_ratio", "Ширина / высота", 1, 0.2, 5, 0.05),
    )),
    Method("fit_to_square", "Вписать в квадрат", "Сохранить пропорции, заполнить свободные поля", "Геометрия", geometry.fit_to_square, (
        integer("size", "Сторона, px", 512, 32, 2048),
        select("background", "Цвет полей", "black", ("black", "white", "gray")),
    )),
    Method("pad_image", "Добавить поля", "Рамка заданной толщины без потери исходного содержания", "Геометрия", geometry.pad_image, (
        f("margin_percent", "Поля, %", 10, 0, 100, 1),
        select("background", "Цвет полей", "black", ("black", "white", "gray")),
    )),
    Method("scale", "Пропорциональный масштаб", "Изменение ширины и высоты одним коэффициентом", "Геометрия", geometry.scale, (
        f("factor", "Масштаб", 1, 0.25, 3, 0.05),
    )),
    Method("translate", "Смещение", "Сдвиг изображения в пределах холста по двум осям", "Геометрия", geometry.translate, (
        f("dx_percent", "Горизонтально, %", 0, -100, 100, 1),
        f("dy_percent", "Вертикально, %", 0, -100, 100, 1),
        select("background", "Цвет фона", "black", ("black", "white", "gray")),
    )),
    Method("grayscale_average", "Полутоновое среднее", "Среднее RGB, lightness, минимум или максимум", "Градации серого", grayscale_average.apply, (
        select("gray_mode", "Формула", "average", ("average", "lightness", "max", "min")),
        boolean("gray_invert", "Инвертировать"),
    ), result_type="IMAGE"),
    Method("grayscale_weighted", "Полутоновое взвешенное", "Линейная комбинация RGB", "Градации серого", grayscale_weighted.apply, (
        f("gray_r_weight", "Вес R", 0.299, 0, 1, 0.001),
        f("gray_g_weight", "Вес G", 0.587, 0, 1, 0.001),
        f("gray_b_weight", "Вес B", 0.114, 0, 1, 0.001),
        boolean("gray_normalize", "Нормализовать", True),
        boolean("gray_invert", "Инвертировать"),
    )),
    Method("grayscale_lightness", "Светлота HSL", "Среднее максимального и минимального каналов RGB", "Градации серого", geometry.grayscale_lightness),
    Method("grayscale_red_channel", "Красный канал", "Показывает интенсивность красного канала", "Градации серого", geometry.grayscale_red_channel),
    Method("grayscale_green_channel", "Зелёный канал", "Показывает интенсивность зелёного канала", "Градации серого", geometry.grayscale_green_channel),
    Method("grayscale_blue_channel", "Синий канал", "Показывает интенсивность синего канала", "Градации серого", geometry.grayscale_blue_channel),
    Method("grayscale_custom_weights", "Свои веса RGB", "Смешивание каналов RGB с настраиваемыми коэффициентами", "Градации серого", geometry.grayscale_custom_weights, (
        f("r_weight", "Вес R", 0.333, 0, 1, 0.01),
        f("g_weight", "Вес G", 0.333, 0, 1, 0.01),
        f("b_weight", "Вес B", 0.334, 0, 1, 0.01),
        boolean("normalize", "Нормализовать сумму весов", True),
    )),
    Method("grayscale_luminance", "Яркость Rec.709", "Y = 0.2126R + 0.7152G + 0.0722B (RGB-кодированные значения)", "Градации серого", geometry.grayscale_luminance),
    Method("grayscale_invert", "Инверсия полутонов", "Инверсия среднего значения каналов RGB", "Градации серого", geometry.grayscale_invert),
    Method("linear_contrast", "Линейный контраст", "Растяжение тонального диапазона", "Контраст", linear_contrast.apply, (
        select("contrast_mode", "Режим", "auto", ("auto", "manual")),
        boolean("contrast_per_channel", "По отдельным каналам"),
        f("contrast_in_min", "Вход минимум", 0, 0, 255, 1),
        f("contrast_in_max", "Вход максимум", 255, 0, 255, 1),
        f("contrast_out_min", "Выход минимум", 0, 0, 255, 1),
        f("contrast_out_max", "Выход максимум", 255, 0, 255, 1),
        f("contrast_clip_low", "Нижнее отсечение, %", 0, 0, 10, 0.1),
        f("contrast_clip_high", "Верхнее отсечение, %", 0, 0, 10, 0.1),
        boolean("contrast_invert", "Инвертировать"),
    )),
    Method("gamma_correction", "Гамма-коррекция", "Нелинейная коррекция яркости", "Контраст", gamma_correction.apply, (
        f("gamma", "Гамма", 0.7, 0.1, 5, 0.05),
        f("gamma_gain", "Усиление", 1, 0, 3, 0.05),
        f("gamma_offset", "Смещение", 0, -1, 1, 0.01),
        select("gamma_channel", "Канал", "all", ("all", "red", "green", "blue")),
        boolean("gamma_invert", "Инвертировать"),
    )),
    Method("blur", "Размытие Gaussian", "Гауссово размытие", "Фильтры", blur.apply, (
        f("radius", "Радиус", 2, 0, 25, 0.25),
    )),
    Method("gray_world", "Серый мир", "Коррекция баланса каналов", "Цветокоррекция", gray_world.apply, (
        f("gray_world_strength", "Сила", 1, 0, 1, 0.05),
        f("gray_world_max_gain", "Макс. усиление", 3, 1, 10, 0.1),
        select("gray_world_statistic", "Статистика", "mean", ("mean", "median")),
        boolean("gray_world_preserve_luminance", "Сохранять яркость", True),
    )),
    Method("color_correction", "Коррекция по опорным цветам", "Изменение цвета по заданным парам", "Цветокоррекция", color_correction.apply, (
        string("color_pairs", "Пары цветов", "", "#RRGGBB>#RRGGBB;..."),
        string("Rsrc", "Исходный цвет", "128,128,128"),
        string("Rdst", "Целевой цвет", "255,160,160"),
        f("strength", "Сила", 1, 0, 2, 0.05),
        f("sigma", "Ширина влияния", 80, 1, 200, 1),
    )),
)

REGISTRY = {method.method_id: method for method in METHODS}
assert len(METHODS) == len(REGISTRY), "Дублируются method_id"


class InvalidParameters(ValueError):
    """Значение параметра не входит в опубликованный контракт метода."""


@lru_cache(maxsize=128)
def parameter_model(method_id: str):
    method = REGISTRY[method_id]
    types = {"float": float, "integer": int, "boolean": bool, "string": str}
    fields = {}
    for p in method.parameters:
        p_type = Literal.__getitem__(p.choices) if p.type == "enum" else types[p.type]
        kwargs = {"description": p.description_ru or p.name_ru}
        if p.type in ("float", "integer"):
            kwargs.update(ge=p.minimum, le=p.maximum)
            if p.type == "float":
                kwargs["allow_inf_nan"] = False
        fields[p.key] = (p_type, Field(default=p.default, **kwargs))
    return create_model(f"{method_id}_params", __config__=ConfigDict(extra="forbid"), **fields)


def validate_parameters(method_id: str, supplied: dict) -> dict:
    try:
        parameters = parameter_model(method_id).model_validate(supplied).model_dump()
    except (ValidationError, ValueError) as exc:
        raise InvalidParameters(str(exc)) from exc
    if method_id == "linear_contrast":
        if parameters["contrast_out_min"] >= parameters["contrast_out_max"]:
            raise InvalidParameters("Выходной минимум должен быть меньше максимума")
        if parameters["contrast_mode"] == "manual" and parameters["contrast_in_min"] >= parameters["contrast_in_max"]:
            raise InvalidParameters("Входной минимум должен быть меньше максимума")
    if method_id == "crop":
        if parameters["left"] >= parameters["right"] or parameters["top"] >= parameters["bottom"]:
            raise InvalidParameters("Правые/нижние границы кадрирования должны быть больше левых/верхних")
    if method_id == "grayscale_custom_weights" and parameters["normalize"]:
        if parameters["r_weight"] + parameters["g_weight"] + parameters["b_weight"] <= 0:
            raise InvalidParameters("Сумма коэффициентов RGB должна быть положительной")
    if method_id == "resize":
        if parameters["width"] * parameters["height"] > 12_000_000:
            raise InvalidParameters("Новый размер превышает 12 млн пикселей")
    if method_id == "color_correction":
        raw = parameters["color_pairs"]
        if raw and (len(raw) > 4096 or len(color_correction.parse_color_pairs(raw)) != len([x for x in raw.split(";") if x.strip()])):
            raise InvalidParameters("Некорректные пары цветов")
        if not raw and (
            color_correction.parse_color(parameters["Rsrc"]) is None
            or color_correction.parse_color(parameters["Rdst"]) is None
        ):
            raise InvalidParameters("Некорректное значение Rsrc/Rdst")
    return parameters


def catalog() -> dict:
    return {"count": len(METHODS), "methods": [method.as_dict() for method in METHODS]}

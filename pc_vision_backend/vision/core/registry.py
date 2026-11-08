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
from vision.methods import geometry, tone_color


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
    group: str = "Основные параметры"
    unit: str = ""

    def as_dict(self):
        value = {
            "key": self.key, "name_ru": self.name_ru, "type": self.type,
            "default": self.default, "description_ru": self.description_ru,
            "group": self.group, "unit": self.unit,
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
    use_cases: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    presets: tuple[dict, ...] = ()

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
            "use_cases": list(self.use_cases), "limitations": list(self.limitations),
            "presets": list(self.presets),
            "json_schema": parameter_model(self.method_id).model_json_schema(),
            "mcp_available": False,  # S12–S13: не показываем несуществующие tools
        }


def f(key, name, default, minimum, maximum, step=0.01, description="", group="Основные параметры", unit=""):
    return Parameter(key, name, "float", default, description, minimum, maximum, step, group=group, unit=unit)


def integer(key, name, default, minimum, maximum, step=1, description="", group="Основные параметры", unit=""):
    return Parameter(key, name, "integer", default, description, minimum, maximum, step, group=group, unit=unit)


def boolean(key, name, default=False, description="", group="Основные параметры"):
    return Parameter(key, name, "boolean", default, description, group=group)


def select(key, name, default, choices, description="", group="Основные параметры"):
    return Parameter(key, name, "enum", default, description, choices=tuple(choices), group=group)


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
    # S03. These are task-oriented transforms, not generic "AI enhancement".
    Method("brightness_adjustment", "Коррекция яркости", "Сдвиг кодированной яркости (Rec.709) на заданное число уровней.", "Свет и контраст",
        tone_color.brightness_adjustment, (
            integer("brightness", "Сдвиг яркости", 0, -100, 100, 1,
                    "Отрицательные значения затемняют, положительные осветляют; уровни 8-битного изображения.", unit="ур."),
        ), use_cases=("Локально тёмная фотография при достаточном диапазоне тонов",),
        limitations=("Добавление яркости не восстанавливает детали из полностью чёрных или выбитых областей.",),
        presets=(dict(name_ru="Чуть светлее", parameters=dict(brightness=20)),
                 dict(name_ru="Чуть темнее", parameters=dict(brightness=-15))),
    ),
    Method("contrast_adjustment", "Контраст вокруг среднесерого", "Линейное растяжение тонов относительно 127.5; 0% не меняет изображение.", "Свет и контраст",
        tone_color.contrast_adjustment, (
            integer("contrast", "Изменение контраста", 0, -100, 100, 1,
                    "−100% даёт среднесерое; +100% удваивает разность с 127.5; возможен клиппинг.", unit="%"),
        ), use_cases=("Недостаточный или избыточный глобальный контраст",),
        limitations=("Не исправляет неравномерное освещение; сильное увеличение срезает света и тени.",),
        presets=(dict(name_ru="Мягче", parameters=dict(contrast=-20)),
                 dict(name_ru="Контрастнее", parameters=dict(contrast=20))),
    ),
    Method("auto_contrast", "Автоконтраст по процентилям", "Растяжение диапазона с отсечением заданной доли крайних пикселей.", "Свет и контраст",
        tone_color.auto_contrast, (
            f("clip_percent", "Отсечь с каждой стороны", 0.5, 0, 5, 0.1,
              "0% — минимум и максимум; 1% — исключить по 1% хвостов распределения.", unit="%"),
            boolean("per_channel", "Растягивать каналы отдельно", False,
                    "Меняет цветовой баланс; выбирайте для отдельных каналов искажения, не для обычного фото.", group="Цвет"),
        ), use_cases=("Слабый общий контраст при известном диапазоне тонов",),
        limitations=("Отдельное растяжение RGB может привести к цветовым сдвигам.",
                     "Однотонный кадр остаётся неизменным, чтобы избежать деления на ноль."),
        presets=(dict(name_ru="Мягко", parameters=dict(clip_percent=0.5)),
                 dict(name_ru="Сильно", parameters=dict(clip_percent=2.0))),
    ),
    Method("histogram_equalization", "Глобальное выравнивание гистограммы", "CDF-выравнивание распределения кодированной яркости с плавным смешиванием.", "Свет и контраст",
        tone_color.histogram_equalization, (
            f("strength", "Сила выравнивания", 0.75, 0, 1, 0.05,
              "1 — полное выравнивание; 0 — оригинал. Может подчеркнуть шум.", unit="×"),
        ), use_cases=("Плоская гистограмма на изображениях документов или объектов",),
        limitations=("Может усилить шум и сделать естественные фотографии неестественными.",
                     "Однотонные входы оставляются неизменными."),
        presets=(dict(name_ru="Бережно", parameters=dict(strength=0.4)),
                 dict(name_ru="Полностью", parameters=dict(strength=1.0))),
    ),
    Method("clahe", "CLAHE — локальный контраст", "Контрастно-ограниченное локальное выравнивание с билинейной интерполяцией плиток.", "Свет и контраст",
        tone_color.clahe, (
            f("clip_limit", "Лимит усиления гистограммы", 2.0, 1, 8, 0.25,
              "Ограничение высоты столбцов гистограммы относительно равномерной плотности; сдерживает шум.", group="Контраст", unit="×"),
            integer("tiles_x", "Сегментов по ширине", 8, 2, 16, 1,
                    "Локальная сетка; больше сегментов — сильнее местная адаптация.", group="Сетка", unit="шт."),
            integer("tiles_y", "Сегментов по высоте", 8, 2, 16, 1,
                    "Небольшие значения подходят крупным объектам, большие — мелким деталям.", group="Сетка", unit="шт."),
            f("strength", "Смешивание с оригиналом", 0.75, 0, 1, 0.05,
              "Уменьшите, если появились артефакты или подчёркнутый шум.", group="Контраст", unit="×"),
        ), use_cases=("Неравномерная освещённость, текстуры и низкоконтрастные детали",),
        limitations=("Не удаляет шум и не восстанавливает отсутствующие детали.",
                     "На очень маленьком изображении фактическая сетка автоматически уменьшается."),
        presets=(dict(name_ru="Деликатно", parameters=dict(clip_limit=1.5, strength=0.5)),
                 dict(name_ru="Детали", parameters=dict(clip_limit=3.0, tiles_x=8, tiles_y=8, strength=0.9))),
    ),
    Method("exposure_correction", "Экспозиция в линейном sRGB", "Множитель света 2^EV в линейном RGB с последующей гамма-кодировкой sRGB.", "Свет и контраст",
        tone_color.exposure_correction, (
            f("exposure_ev", "Коррекция экспозиции", 0.0, -3, 3, 0.1,
              "+1 EV удваивает линейный световой сигнал, −1 EV уменьшает вдвое.", unit="EV"),
        ), use_cases=("Исправление общего недодержанного или передержанного изображения",),
        limitations=("Уже выбитые белые участки не восстанавливаются; возможен клиппинг светов.",),
        presets=(dict(name_ru="Поднять тени", parameters=dict(exposure_ev=0.5)),
                 dict(name_ru="Приглушить", parameters=dict(exposure_ev=-0.5))),
    ),
    Method("levels_correction", "Уровни и гамма средних тонов", "Входные чёрная/белая точки, преобразование x^(1/γ) и выходной диапазон.", "Свет и контраст",
        tone_color.levels_correction, (
            integer("black_point", "Входная чёрная точка", 0, 0, 254, 1,
                    "Значения ниже выбранной границы становятся чёрными (или выходным минимумом).", group="Входные уровни", unit="ур."),
            integer("white_point", "Входная белая точка", 255, 1, 255, 1,
                    "Должна быть строго больше чёрной точки.", group="Входные уровни", unit="ур."),
            f("gamma", "Гамма средних тонов", 1.0, 0.1, 5.0, 0.05,
              "Больше 1 — светлее середина диапазона; меньше 1 — темнее.", group="Входные уровни"),
            integer("output_black", "Выходной минимум", 0, 0, 254, 1,
                    "Минимальное значение результата.", group="Выходные уровни", unit="ур."),
            integer("output_white", "Выходной максимум", 255, 1, 255, 1,
                    "Должен быть строго больше выходного минимума.", group="Выходные уровни", unit="ур."),
            select("mode", "Обрабатывать", "luminance", ("luminance", "channels"),
                   "Каналы отдельно могут менять оттенки; для обычного фото выбирайте яркость.", group="Цвет"),
        ), use_cases=("Подстройка чёрной и белой точки, средних тонов",),
        limitations=("Ошибочно выставленные точки обрезают детали в светах и тенях.",),
        presets=(dict(name_ru="Контраст фото", parameters=dict(black_point=10, white_point=245)),
                 dict(name_ru="Осветлить середину", parameters=dict(gamma=1.3))),
    ),
    Method("saturation", "Насыщенность HSV", "Умножение насыщенности в 8-битном HSV; тон и светлота не задаются.", "Цветокоррекция",
        tone_color.saturation, (
            f("saturation_factor", "Насыщенность", 1.0, 0, 2, 0.05,
              "0 — серый кадр, 1 — оригинал, 2 — удвоение насыщенности (с ограничением).", unit="×"),
        ), use_cases=("Умеренно уменьшить или усилить цветность фотографии",),
        limitations=("При высоких значениях происходит ограничение насыщенности.",
                     "HSV — модель для художественной коррекции, а не точная колориметрия."),
        presets=(dict(name_ru="Приглушить", parameters=dict(saturation_factor=0.7)),
                 dict(name_ru="Выразительнее", parameters=dict(saturation_factor=1.2))),
    ),
    Method("hsv_adjustment", "HSV: оттенок, насыщенность, яркость", "Поворот оттенка по кругу, масштаб насыщенности и Value в пространстве HSV.", "Цветокоррекция",
        tone_color.hsv_adjustment, (
            f("hue_shift", "Сдвиг оттенка", 0, -180, 180, 1,
              "Сдвиг по цветовому кругу, не выборочная перекраска объектов.", group="Цветовой тон", unit="°"),
            f("saturation_factor", "Насыщенность", 1, 0, 2, 0.05,
              "0 — обесцветить; 1 — без изменения.", group="Насыщенность", unit="×"),
            f("value_factor", "Значение V", 1, 0.5, 1.5, 0.05,
              "Не путать с экспозицией: V — максимум из кодированных RGB.", group="Яркость HSV", unit="×"),
        ), use_cases=("Глобальное изменение оттенка для графики и художественных задач",),
        limitations=("Цвет меняется у всех объектов, не только у выбранного; для локальной правки нужна маска.",
                     "8-битная HSV-конверсия вносит небольшое округление."),
        presets=(dict(name_ru="Холоднее", parameters=dict(hue_shift=10)),
                 dict(name_ru="Обесцветить", parameters=dict(saturation_factor=0))),
    ),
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
    if method_id == "levels_correction":
        if parameters["black_point"] >= parameters["white_point"] or parameters["output_black"] >= parameters["output_white"]:
            raise InvalidParameters("Чёрная точка должна быть строго ниже белой")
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

"""Каталог фактически реализованных CV-методов и их параметров.

Реализация алгоритма живёт в vision.methods. Описание используется API,
Android и впоследствии MCP без копирования формул и ограничений.
"""
from dataclasses import dataclass, field
from functools import lru_cache, partial
from typing import Any, Callable, Literal

from pydantic import ConfigDict, Field, ValidationError, create_model

from vision.methods import (
    blur, color_correction, flip_horizontal, gamma_correction, gray_world,
    grayscale_average, grayscale_weighted, linear_contrast,
)
from vision.methods import geometry, tone_color, color_balance, detail_filters, threshold_morph_edges as s05, segmentation as s06
from vision.methods import image_analysis as s07_analysis, frequency as s07_fft, alpha_tools as s06_alpha
from vision.methods import features_s08 as s08
from vision.methods import image_matching as s08_match
from vision.methods import documents_s09 as doc09, ocr_s09 as ocr09
from vision.methods import photo_effects_s10 as s10
from vision.methods import comparison_s11 as s11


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
    input_types: tuple[str, ...] = ("IMAGE",)

    def as_dict(self):
        return {
            "method_id": self.method_id,
            "name_ru": self.name_ru,
            "description_ru": self.description_ru,
            "category": self.category,
            "version": self.version,
            "input_types": list(self.input_types),
            "output_types": [self.result_type],
            "parameters": [p.as_dict() for p in self.parameters],
            "use_cases": list(self.use_cases), "limitations": list(self.limitations),
            "presets": list(self.presets),
            "json_schema": parameter_model(self.method_id).model_json_schema(),
            "mcp_available": True,  # S13: cv_<method_id> registered via FastMCP
            "mcp_tool": f"cv_{self.method_id}",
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


# S09: corner percentages match the 4-point photo picker (TL, TR, BR, BL).
DOC_CORNERS = tuple(
    f(key, label, default, 0, 100, 0.5,
      "Проценты от исходника; порядок углов TL→TR→BR→BL.", group="Углы листа", unit="%")
    for key, label, default in (
        ("tl_x", "Верхний левый X", 5), ("tl_y", "Верхний левый Y", 5),
        ("tr_x", "Верхний правый X", 95), ("tr_y", "Верхний правый Y", 5),
        ("br_x", "Нижний правый X", 95), ("br_y", "Нижний правый Y", 95),
        ("bl_x", "Нижний левый X", 5), ("bl_y", "Нижний левый Y", 95)))
DOC_BOUNDARY = (
    select("corner_mode", "Выбор углов", "auto", ("auto", "manual"),
           "Авто: поиск контура. Вручную: четыре точки на исходном фото.", group="Геометрия"),
    f("min_area_percent", "Минимальная площадь листа", 15, 5, 85, 1,
      "Отсекает небольшие четырёхугольники при автоматическом поиске.", group="Геометрия", unit="%"),
) + DOC_CORNERS + (
    integer("max_side", "Макс. сторона результата", 1800, 400, 2400, 100,
            "Не увеличивает исходное разрешение; уменьшает большие сканы.", group="Экспорт", unit="px"),
)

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
    Method("blur", "Размытие Gaussian (совместимость)", "Гауссово размытие из прежней версии проекта.", "Фильтры", blur.apply, (
        f("radius", "Радиус", 2, 0, 25, 0.25),
    ), version="1.1", use_cases=("Сглаживание мелких деталей и шума без управления ядром",),
        limitations=("Гауссово размытие ослабляет границы объектов, а не восстанавливает детали.",)),
    # S04: task-specific detail filters. Parameter ranges are enforced server-side.
    Method("gaussian_filter", "Gaussian: контролируемое размытие",
        "Свёртка по гауссову ядру с явным размером и σ; смешивание с оригиналом.",
        "Размытие и шум", detail_filters.gaussian_filter, (
            integer("kernel_size", "Размер ядра (нечётный)", 7, 3, 31, 2,
                    "Размер окна свёртки: 3, 5, 7, ... 31. Должен быть нечётным.", group="Пространственный фильтр", unit="px"),
            f("sigma", "Стандартное отклонение σ", 1.5, 0.1, 10, 0.1,
              "Ширина гауссова распределения в пикселях; большая σ сильнее размывает.", group="Пространственный фильтр", unit="px"),
            f("strength", "Смешивание", 1.0, 0, 1, 0.05,
              "0 — исходник, 1 — результат фильтра.", group="Результат", unit="×"),
        ), version="1.0", use_cases=("Сглаживание Gaussian-шума, предварительная обработка перед выделением границ",),
        limitations=("Не сохраняет резкие края и тонкие детали. Обработка выполняется по 8-битному RGB, не RAW.",),
        presets=(dict(name_ru="Деликатно", parameters=dict(kernel_size=5, sigma=0.9, strength=0.65)),
                 dict(name_ru="Сильное", parameters=dict(kernel_size=11, sigma=2.3, strength=1.0))),
    ),
    Method("median_filter", "Медианный фильтр",
        "Заменяет пиксель медианой в окне; подавляет импульсные выбросы.",
        "Размытие и шум", detail_filters.median_filter, (
            integer("kernel_size", "Размер ядра (нечётный)", 3, 3, 9, 2,
                    "3 — бережно, 5–9 — более сильная обработка с потерей тонких деталей.", group="Фильтр", unit="px"),
            f("strength", "Смешивание", 1.0, 0, 1, 0.05,
              "0 — оригинал, 1 — полный результат медианы.", group="Результат", unit="×"),
        ), version="1.0", use_cases=("Импульсный шум «соль и перец», отдельные дефектные пиксели",),
        limitations=("Разрушает тонкие линии и детали при больших ядрах. Не оптимален для Gaussian-шума.",),
        presets=(dict(name_ru="Точечный шум", parameters=dict(kernel_size=3)),
                 dict(name_ru="Сильные выбросы", parameters=dict(kernel_size=5, strength=1.0))),
    ),
    Method("bilateral_filter", "Билатеральный фильтр",
        "Взвешивание соседей по пространственному и цветовому расстоянию.",
        "Размытие и шум", detail_filters.bilateral_filter, (
            integer("diameter", "Диаметр окна (нечётный)", 7, 3, 15, 2,
                    "3–15 пикселей; большие окна значительно замедляют обработку.", group="Окно", unit="px"),
            f("sigma_color", "Допуск по цвету σ", 45, 1, 150, 1,
              "Разница интенсивности 0–255. Малая σ сохраняет контрастные края.", group="Весовые функции", unit="ур."),
            f("sigma_space", "Дистанция σ", 4.0, 0.5, 12, 0.5,
              "Пространственное затухание влияния соседних пикселей.", group="Весовые функции", unit="px"),
            f("strength", "Смешивание", 1.0, 0, 1, 0.05,
              "0 — оригинал, 1 — результат фильтра.", group="Результат", unit="×"),
        ), version="1.0", use_cases=("Сглаживание шума на однородных участках с сохранением контрастных границ",),
        limitations=("Медленнее Gaussian; при большой σ по цвету сглаживает и границы. Не является удалением JPEG-блоков.",),
        presets=(dict(name_ru="Бережно к краям", parameters=dict(diameter=5, sigma_color=25, sigma_space=3)),
                 dict(name_ru="Сильнее", parameters=dict(diameter=9, sigma_color=75, sigma_space=5))),
    ),
    Method("unsharp_mask", "Unsharp Mask: резкость",
        "Повышает локальный контраст относительно размытой копии изображения.",
        "Размытие и шум", detail_filters.unsharp_mask, (
            f("radius", "Радиус", 1.5, 0.1, 5, 0.1,
              "Масштаб усиливаемых деталей: больший радиус создаёт более широкие ореолы.", group="Резкость", unit="px"),
            integer("amount_percent", "Усиление", 125, 0, 300, 5,
                    "100% означает добавление одной величины разницы с размытой копией.", group="Резкость", unit="%"),
            integer("threshold", "Порог изменений", 3, 0, 30, 1,
                    "Разность ниже порога не усиливается; полезно против усиления шума.", group="Защита", unit="ур."),
        ), version="1.0", use_cases=("Усиление видимой резкости достаточно качественного исходного изображения",),
        limitations=("Не восстанавливает реально потерянные детали. Возможны светлые/тёмные ореолы и усиление шума.",),
        presets=(dict(name_ru="Портрет", parameters=dict(radius=1.0, amount_percent=65, threshold=5)),
                 dict(name_ru="Предметы", parameters=dict(radius=1.8, amount_percent=150, threshold=3))),
    ),
    Method("nlm_denoise", "NLM: подавление мелкого шума",
        "Non-local Means сопоставляет похожие фрагменты вместо простого размытия соседей.",
        "Размытие и шум", detail_filters.nlm_denoise, (
            f("h_luma", "Подавление яркостного шума", 7.0, 1, 20, 0.5,
              "Больше — чище ровные участки, но повышается риск потери фактуры.", group="Шум", unit="ур."),
            f("h_color", "Подавление цветного шума", 7.0, 1, 20, 0.5,
              "Отдельная сила для цветных пятен на RGB-изображениях.", group="Шум", unit="ур."),
            f("strength", "Смешивание", 1.0, 0, 1, 0.05,
              "0 — оригинал, 1 — NLM. При запуске отключает обработку, если 0.", group="Результат", unit="×"),
        ), version="1.0", use_cases=("Уменьшение мелкого сенсорного шума на умеренно шумных фото",),
        limitations=("Требует сравнительно много CPU; ограничение 2 млн пикселей. Может сгладить текстуры.",
                     "Не удаляет автоматически блочные JPEG-артефакты."),
        presets=(dict(name_ru="Мягко", parameters=dict(h_luma=4, h_color=4)),
                 dict(name_ru="Больше подавления", parameters=dict(h_luma=11, h_color=10))),
    ),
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
    # S03: reproducible, task-specific linear-light white balance / colour controls.
    Method("white_balance", "Баланс белого по нейтральному цвету",
        "Убирает цветовой оттенок с выбранного серого/белого участка с помощью линейных RGB-усилений.",
        "Цветокоррекция", color_balance.white_balance, (
            string("neutral_hex", "Цвет нейтрального участка", "#808080",
                   "Выберите пипеткой участок, который должен быть серым или белым. Формат #RRGGBB."),
            f("strength", "Сила коррекции", 1.0, 0.0, 1.0, 0.05,
              "0 — оригинал; 1 — вычисленная нейтрализация.", group="Коррекция", unit="×"),
            f("max_gain", "Предельное усиление", 3.0, 1.0, 5.0, 0.1,
              "Предотвращает чрезмерное усиление шумного канала.", group="Защита", unit="×"),
        ), version="1.1", use_cases=("Есть известный нейтральный объект: серая карта, белая бумага без бликов.",),
        limitations=("Пипетка должна указывать на действительно нейтральный материал, не на яркую окрашенную область.",
                     "Свет с несколькими источниками не исправить одной глобальной коррекцией; излишнее усиление добавляет шум."),
        presets=(dict(name_ru="Бережно", parameters=dict(strength=0.6, max_gain=2.0)),
                 dict(name_ru="Полная нейтрализация", parameters=dict(strength=1.0, max_gain=3.0))),
    ),
    Method("auto_white_balance", "Автобаланс по нейтральным областям",
        "Ищет светлые/средние малоцветные пиксели, оценивает медианный цвет и корректирует каналы.",
        "Цветокоррекция", color_balance.auto_white_balance, (
            f("strength", "Сила коррекции", 0.8, 0, 1, 0.05,
              "Уменьшайте, если в кадре нет надёжных серых объектов.", group="Коррекция", unit="×"),
            f("max_gain", "Лимит усиления", 2.5, 1, 5, 0.1,
              "Ограничение усиления теневого/шумного канала.", group="Защита", unit="×"),
            f("neutral_chroma", "Макс. относительная цветность", 0.30, 0.02, 0.5, 0.01,
              "Меньше — строгое выделение нейтральных областей; больше — больше риск ложных кандидатов.", group="Выделение нейтрального", unit="×"),
            integer("min_luma", "Мин. яркость", 20, 0, 254, 1,
                    "Исключает слишком тёмные пиксели.", group="Выделение нейтрального"),
            integer("max_luma", "Макс. яркость", 235, 1, 255, 1,
                    "Исключает почти выбитые света.", group="Выделение нейтрального"),
        ), version="1.1", use_cases=("Сцена содержит нейтральные участки с небольшим цветовым оттенком.",),
        limitations=("Без достаточного количества нейтральных кандидатов изображение остаётся неизменным.",
                     "Нейтральный на вид пиксель не всегда принадлежит серому объекту: проверяйте результат."),
        presets=(dict(name_ru="Осторожно", parameters=dict(strength=0.5, neutral_chroma=0.2)),
                 dict(name_ru="Найти больше", parameters=dict(neutral_chroma=0.4, max_gain=2.0))),
    ),
    Method("rgb_balance", "Баланс RGB по каналам",
        "Умножает каждый канал в линейном sRGB с регулируемой силой, сохраняя альфа-канал.",
        "Цветокоррекция", color_balance.rgb_balance, (
            f("red_gain", "Красный", 1, 0.5, 2, 0.01, "Линейный усилитель красного канала.", group="Усиления RGB", unit="×"),
            f("green_gain", "Зелёный", 1, 0.5, 2, 0.01, "Линейный усилитель зелёного канала.", group="Усиления RGB", unit="×"),
            f("blue_gain", "Синий", 1, 0.5, 2, 0.01, "Линейный усилитель синего канала.", group="Усиления RGB", unit="×"),
            f("strength", "Сила", 1, 0, 1, 0.05, "Смешивание RGB-усилений с оригиналом в линейном свете.", group="Коррекция", unit="×"),
        ), version="1.1", use_cases=("Ручное исправление цветового оттенка, когда известны нужные усиления каналов.",),
        limitations=("Может вызвать отсечение ярких значений и изменить цвет неселективно; не имитирует ICC-профиль." ,),
        presets=(dict(name_ru="Утеплить", parameters=dict(red_gain=1.08, blue_gain=0.92)),
                 dict(name_ru="Охладить", parameters=dict(red_gain=0.92, blue_gain=1.08))),
    ),
    Method("temperature_tint", "Температура и оттенок (CIE D)",
        "Хроматическая адаптация Bradford между D65 и дневным белым по CIE D. Для цветового грейдинга.",
        "Цветокоррекция", color_balance.temperature_tint, (
            integer("temperature_k", "Цветовая температура", 6504, 4000, 10000, 100,
                    "Относительный сдвиг белого от D65, НЕ измеренная температура освещения снимка.", group="Дневной белый", unit="K"),
            f("tint", "Сдвиг зелёный / пурпурный", 0, -1, 1, 0.05,
              "+1 смещает точку белого к зелёному, −1 к пурпурному (в CIE xy).", group="Оттенок"),
            f("strength", "Сила адаптации", 1, 0, 1, 0.05,
              "Плавная интерполяция в линейном sRGB.", group="Коррекция", unit="×"),
        ), version="1.1", use_cases=("Тонкая стилизация света, цветовой грейдинг дневных кадров, настройка белой точки." ,),
        limitations=("Это художественная адаптация кодированного sRGB, а не измерение освещения или RAW-баланс белого.",
                     "За пределами цветового охвата возможен клиппинг; для ламп накаливания CIE D не подходит."),
        presets=(dict(name_ru="Теплее", parameters=dict(temperature_k=5000)),
                 dict(name_ru="Холоднее", parameters=dict(temperature_k=8500))),
    ),
    Method("vibrance", "Умная насыщенность (Vibrance)",
        "Больше изменяет слабонасыщенные цвета, оставляет нейтральные и сильно насыщенные почти без изменений.",
        "Цветокоррекция", color_balance.vibrance, (
            f("amount", "Степень", 0.0, -1, 1, 0.05,
              "Положительное значение усиливает приглушённые цвета; отрицательное уменьшает.", unit="×"),
        ), version="1.1", use_cases=("Деликатная коррекция выцветшего кадра без общего сильного увеличения насыщенности.",),
        limitations=("Используется 8-битный HSV: возможны округления. Это не модель восприятия и не распознавание кожи." ,),
        presets=(dict(name_ru="Приглушить", parameters=dict(amount=-0.4)),
                 dict(name_ru="Подчеркнуть", parameters=dict(amount=0.4))),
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

    # S04: a fast linear baseline and controlled high-boost sharpening.
    Method("box_blur", "Box Blur: равномерное размытие", "Быстрое усреднение окрестности без защиты границ.",
        "Размытие и шум", detail_filters.box_blur, (
            integer("kernel_size", "Размер окна", 5, 3, 31, 2,
                    "Нечётное окно, например 3, 5, 7; большие окна скрывают мелкие детали.", unit="px"),
            f("strength", "Сила смешивания", 1.0, 0, 1, 0.05,
              "0 — без изменений, 1 — полный результат."),
        ), use_cases=("Быстрое усреднение фонового шума", "Контрольный фильтр для сравнения алгоритмов"),
        limitations=("Сильнее сглаживает границы, чем bilateral; не восстанавливает детали.",),
        presets=(dict(name_ru="Мягко", parameters=dict(kernel_size=3, strength=0.5)),
                 dict(name_ru="Фон", parameters=dict(kernel_size=9, strength=1.0))),
    ),
    Method("high_boost_sharpen", "High-Boost: усиление деталей", "Исходник плюс усиленная разница с Gaussian-размытием.",
        "Размытие и шум", detail_filters.high_boost_sharpen, (
            f("radius", "Масштаб деталей σ", 1.0, 0.3, 5, 0.1, unit="px"),
            f("amount", "Усиление деталей", 0.8, 0, 2.5, 0.05,
              "0 — без изменений. Большие значения могут создать ореолы."),
            integer("threshold", "Защита слабых изменений", 3, 0, 30, 1,
                    "Разности ниже порога не усиливаются, что снижает усиление шума."),
        ), use_cases=("Аккуратное повышение локального контраста контуров",),
        limitations=("Не исправляет расфокусировку и сильное смазывание; возможны ореолы.",),
        presets=(dict(name_ru="Бережно", parameters=dict(radius=0.8, amount=0.5, threshold=5)),
                 dict(name_ru="Предметы", parameters=dict(radius=1.5, amount=1.3, threshold=3))),
    ),
    # S05: thresholding yields binary L masks, always stored losslessly as PNG.
    Method("global_threshold", "Глобальный порог", "Белые пиксели строго выше заданной яркости.",
        "Порог", s05.global_threshold, (
            integer("threshold", "Порог яркости", 127, 0, 255, 1,
                    "Сначала вычисляется яркость RGB, затем значения > порога становятся белыми."),
            boolean("invert", "Инвертировать маску", False,
                    "В обычном режиме светлый объект белый (foreground)."),
        ), result_type="MASK", use_cases=("Объекты на однородном фоне", "Подготовка бинарных масок"),
        limitations=("Не справляется с сильной неравномерностью освещения.", "Выход — 8-битная чёрно-белая маска, без alpha."),
        presets=(dict(name_ru="Светлые объекты", parameters=dict(threshold=180)),
                 dict(name_ru="Тёмные объекты", parameters=dict(threshold=90, invert=True))),
    ),
    Method("otsu_threshold", "Порог Оцу", "Автоматический глобальный порог по гистограмме яркости.",
        "Порог", s05.otsu_threshold, (
            integer("blur_size", "Предварительное размытие", 1, 1, 11, 2,
                    "1 — выключено, 3–11 — Gaussian-размытие перед поиском порога.", unit="px"),
            boolean("invert", "Инвертировать маску"),
        ), result_type="MASK", use_cases=("Двухмодальные гистограммы; документ на ровном фоне",),
        limitations=("При плохом разделении яркостей или неравномерном свете может ошибаться.",),
        presets=(dict(name_ru="Без сглаживания", parameters=dict(blur_size=1)),
                 dict(name_ru="Меньше шума", parameters=dict(blur_size=5))),
    ),
    Method("adaptive_mean_threshold", "Локальный порог: среднее", "Порог из среднего соседей минус C.",
        "Порог", s05.adaptive_mean_threshold, (
            integer("block_size", "Размер локального окна", 15, 3, 61, 2,
                    "Нечётный размер окна, пиксели.", unit="px"),
            f("c_offset", "Смещение C", 5, -30, 30, 0.5,
              "Вычитается из локального среднего; положительное значение облегчает попадание в белую область."),
            boolean("invert", "Инвертировать маску"),
        ), result_type="MASK", use_cases=("Текст и объекты при неравномерном освещении",),
        limitations=("Может создавать зернистую маску в шумных областях.",),
        presets=(dict(name_ru="Документ", parameters=dict(block_size=21, c_offset=7)),
                 dict(name_ru="Мелкие детали", parameters=dict(block_size=9, c_offset=3))),
    ),
    Method("adaptive_gaussian_threshold", "Локальный порог: Gaussian", "Порог из взвешенного Gaussian-среднего минус C.",
        "Порог", s05.adaptive_gaussian_threshold, (
            integer("block_size", "Размер локального окна", 15, 3, 61, 2,
                    "Нечётное окно Gaussian.", unit="px"),
            f("c_offset", "Смещение C", 5, -30, 30, 0.5),
            boolean("invert", "Инвертировать маску"),
        ), result_type="MASK", use_cases=("Выделение текста/линий при плавных перепадах света",),
        limitations=("Окно и смещение подбираются к масштабу деталей; цветная информация теряется.",),
        presets=(dict(name_ru="Мелкий текст", parameters=dict(block_size=11, c_offset=3)),
                 dict(name_ru="Скан", parameters=dict(block_size=25, c_offset=8))),
    ),
    Method("erosion", "Эрозия маски", "Уменьшает белые области и тонкие выступы.",
        "Морфология", s05.erosion, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1,
                    "Перед операцией изображение переводится в двоичную маску."),
            boolean("invert", "Тёмный объект — белый foreground", False),
            integer("kernel_size", "Размер структурного элемента", 3, 3, 31, 2,
                    "Только нечётные размеры.", unit="px"),
            select("kernel_shape", "Форма ядра", "ellipse", ("rect", "ellipse", "cross")),
            integer("iterations", "Число повторов", 1, 1, 5),
        ), result_type="MASK", use_cases=("Отделение касающихся объектов",),
        limitations=("Может полностью удалить мелкие объекты.", "Вход повторно бинаризуется по выбранному порогу."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(kernel_size=3, iterations=1)),
                 dict(name_ru="Крупнее", parameters=dict(kernel_size=7, iterations=1))),
    ),
    Method("dilation", "Дилатация маски", "Расширяет белые области, объединяет близкие области.",
        "Морфология", s05.dilation, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1,
                    "Перед операцией изображение переводится в двоичную маску."),
            boolean("invert", "Тёмный объект — белый foreground", False),
            integer("kernel_size", "Размер структурного элемента", 3, 3, 31, 2,
                    "Только нечётные размеры.", unit="px"),
            select("kernel_shape", "Форма ядра", "ellipse", ("rect", "ellipse", "cross")),
            integer("iterations", "Число повторов", 1, 1, 5),
        ), result_type="MASK", use_cases=("Заполнение небольших пробелов",),
        limitations=("Может слить соседние объекты.", "Вход повторно бинаризуется по выбранному порогу."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(kernel_size=3, iterations=1)),
                 dict(name_ru="Крупнее", parameters=dict(kernel_size=7, iterations=1))),
    ),
    Method("opening", "Открытие маски", "Эрозия с последующей дилатацией.",
        "Морфология", s05.opening, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1,
                    "Перед операцией изображение переводится в двоичную маску."),
            boolean("invert", "Тёмный объект — белый foreground", False),
            integer("kernel_size", "Размер структурного элемента", 3, 3, 31, 2,
                    "Только нечётные размеры.", unit="px"),
            select("kernel_shape", "Форма ядра", "ellipse", ("rect", "ellipse", "cross")),
            integer("iterations", "Число повторов", 1, 1, 5),
        ), result_type="MASK", use_cases=("Удаление изолированных белых точек",),
        limitations=("Тонкие линии и небольшие объекты могут исчезнуть.", "Вход повторно бинаризуется по выбранному порогу."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(kernel_size=3, iterations=1)),
                 dict(name_ru="Крупнее", parameters=dict(kernel_size=7, iterations=1))),
    ),
    Method("closing", "Закрытие маски", "Дилатация с последующей эрозией.",
        "Морфология", s05.closing, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1,
                    "Перед операцией изображение переводится в двоичную маску."),
            boolean("invert", "Тёмный объект — белый foreground", False),
            integer("kernel_size", "Размер структурного элемента", 3, 3, 31, 2,
                    "Только нечётные размеры.", unit="px"),
            select("kernel_shape", "Форма ядра", "ellipse", ("rect", "ellipse", "cross")),
            integer("iterations", "Число повторов", 1, 1, 5),
        ), result_type="MASK", use_cases=("Соединение разрывов; закрытие мелких чёрных дыр",),
        limitations=("Может объединять отдельные объекты.", "Вход повторно бинаризуется по выбранному порогу."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(kernel_size=3, iterations=1)),
                 dict(name_ru="Крупнее", parameters=dict(kernel_size=7, iterations=1))),
    ),
    Method("morph_gradient", "Морфологический градиент", "Разность дилатации и эрозии бинарной маски.",
        "Морфология", s05.morph_gradient, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1,
                    "Перед операцией изображение переводится в двоичную маску."),
            boolean("invert", "Тёмный объект — белый foreground", False),
            integer("kernel_size", "Размер структурного элемента", 3, 3, 31, 2,
                    "Только нечётные размеры.", unit="px"),
            select("kernel_shape", "Форма ядра", "ellipse", ("rect", "ellipse", "cross")),
            integer("iterations", "Число повторов", 1, 1, 5),
        ), result_type="MASK", use_cases=("Внешние и внутренние границы бинарных фигур",),
        limitations=("Толщина контура зависит от ядра.", "Вход повторно бинаризуется по выбранному порогу."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(kernel_size=3, iterations=1)),
                 dict(name_ru="Крупнее", parameters=dict(kernel_size=7, iterations=1))),
    ),
    Method("sobel_edges", "Границы Sobel", "Амплитуда пространственного градиента яркости.",
        "Границы и контуры", s05.sobel_edges, (
            integer("kernel_size", "Размер ядра Sobel", 3, 3, 7, 2, unit="px"),
            f("gain", "Масштаб градиента", 0.5, 0.05, 5, 0.05,
              "Абсолютная амплитуда, без нормировки по максимуму картинки."),
            integer("threshold", "Отсечение слабых границ", 0, 0, 255, 1,
                    "0 — отображать градации серого; >0 — выдавать бинарную карту."),
        ), use_cases=("Карта интенсивности границ; анализ горизонтальных и вертикальных переходов",),
        limitations=("Без предварительной фильтрации усиливает шум; максимум ядра 7.",),
        presets=(dict(name_ru="Мягко", parameters=dict(kernel_size=3, gain=0.3)),
                 dict(name_ru="Чёткие границы", parameters=dict(kernel_size=3, gain=0.8, threshold=60))),
    ),
    Method("laplacian_edges", "Границы Laplacian", "Абсолютная величина второй производной яркости.",
        "Границы и контуры", s05.laplacian_edges, (
            integer("kernel_size", "Размер ядра", 3, 1, 7, 2, unit="px"),
            f("gain", "Масштаб отклика", 0.5, 0.05, 5, 0.05),
            integer("threshold", "Отсечение слабых границ", 0, 0, 255, 1),
        ), use_cases=("Поиск резких перепадов, исследование деталей",),
        limitations=("Вторая производная особо чувствительна к шуму; возможны двойные линии.",),
        presets=(dict(name_ru="Стандарт", parameters=dict(kernel_size=3, gain=0.5)),
                 dict(name_ru="Пороговая карта", parameters=dict(kernel_size=3, threshold=80))),
    ),
    Method("canny_edges", "Границы Canny", "Подавление немаксимумов и гистерезисная связь границ.",
        "Границы и контуры", s05.canny_edges, (
            integer("low_threshold", "Нижний порог", 50, 0, 254, 1,
                    "Нижний порог гистерезиса; строго ниже верхнего."),
            integer("high_threshold", "Верхний порог", 150, 1, 255, 1,
                    "Сильные границы сохраняются; более слабые — при связи с ними."),
            integer("aperture_size", "Размер ядра Sobel", 3, 3, 7, 2, unit="px"),
            boolean("l2_gradient", "Точная L2-норма градиента", True),
            integer("blur_size", "Предварительный Gaussian", 3, 1, 9, 2, unit="px"),
        ), result_type="MASK", use_cases=("Контуры объектов для последующей геометрической обработки",),
        limitations=("Параметры зависят от контраста сцены; не определяет класс объектов.",),
        presets=(dict(name_ru="Детально", parameters=dict(low_threshold=30, high_threshold=100)),
                 dict(name_ru="Сильные границы", parameters=dict(low_threshold=90, high_threshold=200))),
    ),
    Method("contour_boxes", "Контуры: ограничивающие прямоугольники", "Находит внешние контуры белых областей и рисует bounding boxes.",
        "Границы и контуры", s05.contour_boxes, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1),
            boolean("invert", "Выделять тёмные объекты"),
            integer("min_area", "Мин. геометрическая площадь", 40, 0, 1000000, 1,
                    "Площадь контура в пикселях² (cv2.contourArea), не число белых пикселей.", unit="px²"),
            integer("max_objects", "Макс. объектов", 50, 1, 200, 1),
            integer("thickness", "Толщина линии", 2, 1, 10, 1, unit="px"),
        ), result_type="OVERLAY", use_cases=("Поиск и визуализация отдельных областей на однородном фоне",),
        limitations=("Обрабатываются только внешние контуры; при касании объекты могут объединиться.",
                     "Цвет выделения фиксирован; координаты соответствуют исходному размеру изображения; лимит 4 млн пикселей."),
        presets=(dict(name_ru="Мелкие объекты", parameters=dict(min_area=5, thickness=1)),
                 dict(name_ru="Только крупные", parameters=dict(min_area=500, max_objects=20))),
    ),
    Method("contour_hulls", "Контуры: выпуклые оболочки", "Находит внешние контуры объектов и рисует convex hull.",
        "Границы и контуры", s05.contour_hulls, (
            integer("input_threshold", "Порог входной маски", 127, 0, 255, 1),
            boolean("invert", "Выделять тёмные объекты"),
            integer("min_area", "Мин. геометрическая площадь", 40, 0, 1000000, 1,
                    "Площадь контура в пикселях² (cv2.contourArea), не число белых пикселей.", unit="px²"),
            integer("max_objects", "Макс. объектов", 50, 1, 200, 1),
            integer("thickness", "Толщина линии", 2, 1, 10, 1, unit="px"),
        ), result_type="OVERLAY", use_cases=("Поиск и визуализация отдельных областей на однородном фоне",),
        limitations=("Обрабатываются только внешние контуры; при касании объекты могут объединиться.",
                     "Цвет выделения фиксирован; координаты соответствуют исходному размеру изображения; лимит 4 млн пикселей."),
        presets=(dict(name_ru="Мелкие объекты", parameters=dict(min_area=5, thickness=1)),
                 dict(name_ru="Только крупные", parameters=dict(min_area=500, max_objects=20))),
    ),

    # S06: segmented regions/masks, respecting image and memory limits.
    Method("connected_components", "Связные компоненты: подсчёт", "Нумерует независимые белые области; API возвращает количество и точные площади в пикселях.",
        "Сегментация и маски", s06.connected_components, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            boolean("invert", "Тёмные объекты на светлом фоне"),
            integer("min_area", "Минимальная площадь", 25, 1, 1000000, description="Отсекает мелкий шум. Площадь в пикселях, а не геометрическая площадь контура.", unit="px²"),
            integer("connectivity", "Связность (4 или 8)", 8, 4, 8, 4),
            integer("max_objects", "Максимум подписанных объектов", 100, 1, 200),
        ), result_type="OVERLAY", version="1.0", use_cases=("Подсчёт отдельных предметов на контрастном фоне",),
        limitations=("Соприкасающиеся объекты образуют одну компоненту; числа измеряются в пикселях, не см².",),
        presets=(dict(name_ru="Белые объекты", parameters=dict(threshold=127, min_area=25)),
                 dict(name_ru="Тёмные объекты", parameters=dict(threshold=120, invert=True, min_area=100))),
    ),
    Method("remove_small_objects", "Очистка маски: удалить мелкие", "Удаляет компоненты меньше заданной площади (белое = объект).",
        "Сегментация и маски", s06.remove_small_objects, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            boolean("invert", "Тёмные объекты"),
            integer("min_area", "Минимальная площадь", 100, 1, 1000000, unit="px²"),
            integer("connectivity", "Связность (4 или 8)", 8, 4, 8, 4),
        ), result_type="MASK", use_cases=("Удаление точечного мусора и мелких островков после бинаризации",),
        limitations=("Удаляет и реальные объекты ниже выбранного порога площади.",),
        presets=(dict(name_ru="Мелкий шум", parameters=dict(min_area=25)),
                 dict(name_ru="Крупные объекты", parameters=dict(min_area=500))),
    ),
    Method("fill_holes", "Очистка маски: заполнить отверстия", "Заполняет тёмные отверстия внутри белых объектов, не затрагивая фон по краям.",
        "Сегментация и маски", s06.fill_holes, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            boolean("invert", "Тёмные объекты"),
            integer("max_hole_area", "Максимальная площадь отверстия", 10000, 1, 1000000, unit="px²"),
            integer("connectivity", "Связность (4 или 8)", 8, 4, 8, 4),
        ), result_type="MASK", use_cases=("Подготовка сплошных силуэтов к подсчёту площади",),
        limitations=("Отверстия, соединённые с внешним фоном, не заполняются.",),
        presets=(dict(name_ru="Малые отверстия", parameters=dict(max_hole_area=100)),
                 dict(name_ru="Крупные отверстия", parameters=dict(max_hole_area=100000))),
    ),
    Method("color_mask_hsv", "Цветовая маска HSV", "Отбор области по H, S и V, включая диапазон оттенков через ноль для красного.",
        "Сегментация и маски", s06.color_mask_hsv, (
            integer("hue_min", "Тон H: начало (0–179)", 0, 0, 179, description="Красный около 0/179; если начало больше конца, диапазон пересекает ноль.", group="Оттенок"),
            integer("hue_max", "Тон H: конец (0–179)", 179, 0, 179, group="Оттенок"),
            integer("saturation_min", "Насыщенность: минимум", 60, 0, 255, group="Насыщенность"),
            integer("saturation_max", "Насыщенность: максимум", 255, 0, 255, group="Насыщенность"),
            integer("value_min", "Яркость: минимум", 40, 0, 255, group="Яркость"),
            integer("value_max", "Яркость: максимум", 255, 0, 255, group="Яркость"),
        ), result_type="MASK", use_cases=("Выделение цветных объектов на фоне другого цвета",),
        limitations=("HSV относится к кодированному RGB; блики и тени могут выпадать из диапазона.",),
        presets=(dict(name_ru="Красные объекты", parameters=dict(hue_min=170, hue_max=10, saturation_min=90, value_min=50)),
                 dict(name_ru="Зелёные объекты", parameters=dict(hue_min=35, hue_max=85, saturation_min=50))),
    ),
    Method("kmeans_segmentation", "K-means: цветовые области", "Детерминированная кластеризация RGB по цветам с сохранением размеров и прозрачности.",
        "Сегментация и маски", s06.kmeans_segmentation, (
            integer("clusters", "Число цветовых кластеров", 5, 2, 8),
            integer("max_iterations", "Максимум итераций", 15, 2, 30),
            integer("max_samples", "Образцов для обучения", 12000, 500, 20000),
        ), use_cases=("Упрощение цветов, подготовка к выделению областей",),
        limitations=("K-means разделяет цвета, не смысловые объекты; скорость зависит от разрешения.",),
        presets=(dict(name_ru="3 цвета", parameters=dict(clusters=3)),
                 dict(name_ru="8 цветов", parameters=dict(clusters=8))),
    ),
    Method("region_growing", "Рост области от точки", "Непрерывная область близкого RGB-цвета, начиная с выбранной точки.",
        "Сегментация и маски", s06.region_growing, (
            f("seed_x_percent", "Точка X, %", 50, 0, 100, 0.1, group="Опорная точка"),
            f("seed_y_percent", "Точка Y, %", 50, 0, 100, 0.1, group="Опорная точка"),
            integer("tolerance", "Допуск RGB-каналов", 20, 0, 100),
            integer("connectivity", "Связность (4 или 8)", 8, 4, 8, 4),
        ), result_type="MASK", use_cases=("Выделение однородной поверхности по нажатию на фото",),
        limitations=("Сходные по цвету соседние области могут сливаться; сравнение фиксировано относительно опорного пикселя.",),
        presets=(dict(name_ru="Точно", parameters=dict(tolerance=8)),
                 dict(name_ru="Широкая область", parameters=dict(tolerance=40))),
    ),
    Method("grabcut_foreground", "GrabCut: объект в прямоугольнике", "Итеративное выделение переднего плана с альфа-каналом PNG.",
        "Сегментация и маски", s06.grabcut_foreground, (
            f("rect_left", "Прямоугольник: слева, %", 10, 0, 98, 0.1, group="Область объекта"),
            f("rect_top", "Прямоугольник: сверху, %", 10, 0, 98, 0.1, group="Область объекта"),
            f("rect_right", "Прямоугольник: справа, %", 90, 2, 100, 0.1, group="Область объекта"),
            f("rect_bottom", "Прямоугольник: снизу, %", 90, 2, 100, 0.1, group="Область объекта"),
            integer("iterations", "Число итераций", 3, 1, 5),
            f("feather_radius", "Смягчение края, σ", 0, 0, 5, 0.25, unit="px"),
        ), use_cases=("Отделить предмет от контрастного фона без ручной маски",),
        limitations=("Объект должен целиком находиться внутри прямоугольника; сложные волосы и однотонный фон требуют уточнения маски.",
                     "Ограничение 1,5 млн пикселей на синхронную обработку."),
        presets=(dict(name_ru="Предмет", parameters=dict(iterations=3, feather_radius=0)),
                 dict(name_ru="Мягкий край", parameters=dict(iterations=4, feather_radius=1.25))),
    ),
    Method("brightness_alpha", "Прозрачность по яркости", "Удаляет тёмный или светлый фон по яркости; экспорт RGBA PNG.",
        "Сегментация и маски", s06.brightness_alpha, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            integer("softness", "Плавность перехода", 15, 0, 100),
            boolean("invert", "Удалить светлый фон"),
        ), use_cases=("Прозрачность для сканов с контрастным фоном и однотонных иконок",),
        limitations=("Это яркостная маска, не интеллектуальное удаление фона; схожая яркость объекта тоже станет прозрачной.",),
        presets=(dict(name_ru="Чёрный фон", parameters=dict(threshold=70, softness=10)),
                 dict(name_ru="Белый фон", parameters=dict(threshold=190, softness=15, invert=True))),
    ),
    Method("watershed_split", "Watershed: разделение соседних", "Разделяет соприкасающиеся яркие области маркерами расстояний; красные линии — границы.",
        "Сегментация и маски", s06.watershed_split, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            boolean("invert", "Тёмные объекты"),
            f("peak_ratio", "Порог уверенного центра", 0.4, 0.1, 0.8, 0.05),
            integer("kernel_size", "Морфологическое ядро", 3, 3, 9, 2),
        ), result_type="OVERLAY", use_cases=("Разделение соседних круглых объектов после бинаризации",),
        limitations=("Касания и шум могут создавать ложные области; это не обученная сегментационная модель.",),
        presets=(dict(name_ru="Плотные объекты", parameters=dict(peak_ratio=0.5)),
                 dict(name_ru="Мелкие объекты", parameters=dict(peak_ratio=0.3, kernel_size=3))),
    ),
    # S06: инструменты уточнения RGBA-канала и визуальной проверки композиции.
    Method("alpha_refine", "Уточнение альфа-края", "Эрозия/расширение и Gaussian feather альфа-маски PNG.",
        "Сегментация и маски", s06_alpha.refine_alpha, (
            select("operation", "Изменить край", "erode", ("none", "erode", "dilate"),
                   "Эрозия сужает область, расширение включает соседние пиксели.", group="Граница маски"),
            integer("radius", "Радиус изменения", 1, 0, 8, 1, "В пикселях исходного изображения.", group="Граница маски", unit="px"),
            f("feather", "Смягчение σ", 0.0, 0, 10, 0.25, "Размытие только альфа-канала.", group="Граница маски", unit="px"),
        ), version="1.0", result_type="IMAGE", use_cases=("Очистка края после GrabCut и ручной маски",),
        limitations=("Если альфа-канала нет, результат останется непрозрачным.", "При сильном смягчении возможны полупрозрачные ореолы."),
        presets=(dict(name_ru="Сузить край", parameters=dict(operation="erode", radius=1, feather=0)),
                 dict(name_ru="Смягчить", parameters=dict(operation="none", radius=0, feather=1.25))),
    ),
    Method("alpha_composite", "Проверить маску на фоне", "Накладывает RGBA на ровный фон с сохранением прозрачного смешивания.",
        "Сегментация и маски", s06_alpha.alpha_composite, (
            select("background", "Цвет фона", "white", ("white", "black", "gray"),
                   "Выводит непрозрачное RGB; исходный альфа-канал при экспорте этой версии не сохраняется."),
        ), use_cases=("Проверка качества края сегментированного объекта",),
        limitations=("Экспорт результата — непрозрачное изображение.",),
    ),
    # S07: количественная диагностика и визуализация спектра.
    Method("image_statistics", "Гистограммы и качество", "RGB/серые гистограммы и числовые показатели по непрозрачным пикселям.",
        "Аналитика изображения", s07_analysis.apply, result_type="ANALYSIS", version="1.0",
        use_cases=("Проверка пересвета, яркости, контраста, частотных деталей и преобладающих цветов",),
        limitations=("Оценка резкости — дисперсия Laplacian, не абсолютный показатель фокуса.",
                     "MAD — оценка высокочастотных отклонений, может включать текстуру.",
                     "Яркость рассчитана по sRGB-кодированным значениям, не по фотометрической модели.",
                     "Изображения полностью прозрачные нельзя анализировать."),
    ),
    Method("fft_spectrum", "FFT: амплитудный спектр", "Логарифм модуля FFT, центрированный спектр 8-битного серого.",
        "Частотная обработка", s07_fft.spectrum, (
            f("percentile", "Контраст спектра (процентиль)", 99.5, 95, 100, 0.1,
              "Уровень 255 соответствует процентилю ненулевых log(1+|FFT|/N).", group="Нормализация", unit="%"),
            boolean("window", "Оконная функция Hann", True,
                    "Уменьшает утечки спектра из-за резких границ кадра.", group="Нормализация"),
        ), result_type="SPECTRUM", use_cases=("Анализ повторяющихся структур и периодического шума",),
        limitations=("Нулевая частота (DC) убрана из визуализации; это не исходная фотография.",
                     "Нормировка зависит от сцены и выбранного процентиля.",
                     "FFT ограничен одним миллионом пикселей."),
        presets=(dict(name_ru="Детали спектра", parameters=dict(percentile=99.0, window=True)),
                 dict(name_ru="Без окна", parameters=dict(percentile=99.5, window=False))),
    ),
    Method("fft_low_pass", "FFT: низкие частоты", "Гауссов НЧ-фильтр в частотной области, подавляет мелкие детали.",
        "Частотная обработка", s07_fft.low_pass, (
            f("cutoff_percent", "Ширина НЧ", 12, 1, 100, 1,
              "100% соответствует частоте Найквиста (0,5 цикла/px) по оси; на этой границе H≈0,607.",
              group="Спектр", unit="%"),
        ), use_cases=("Исследование крупномасштабных структур, подавление высоких частот",),
        limitations=("Может давать ореолы на границах при циклическом допущении FFT.",
                     "Это частотный фильтр sRGB, не алгоритм восстановления.",),
        presets=(dict(name_ru="Сильное сглаживание", parameters=dict(cutoff_percent=5)),
                 dict(name_ru="Бережнее", parameters=dict(cutoff_percent=30))),
    ),
    Method("fft_high_pass", "FFT: высокие частоты", "Выделяет высокочастотные детали как signed-residual на фоне 128.",
        "Частотная обработка", s07_fft.high_pass, (
            f("cutoff_percent", "Срез низких частот", 12, 1, 100, 1, group="Спектр", unit="%"),
            f("gain", "Контраст деталей", 1.0, 0.1, 4, 0.1, group="Визуализация", unit="×"),
        ), result_type="DETAIL", use_cases=("Диагностика текстуры, высокочастотных шумов",),
        limitations=("128 — нулевое отклонение; результат является картой деталей, а не улучшенной фотографией.",
                     "Усиливает шум вместе с текстурами."),
    ),
    Method("fft_band_pass", "FFT: полосовой фильтр", "Полоса частот как карта деталей относительно нейтрального серого 128.",
        "Частотная обработка", s07_fft.band_pass, (
            f("low_percent", "Нижняя граница полосы", 5, 1, 80, 1, group="Частотная полоса", unit="%"),
            f("high_percent", "Верхняя граница полосы", 35, 2, 100, 1, group="Частотная полоса", unit="%"),
            f("gain", "Контраст деталей", 1.0, 0.1, 4, 0.1, group="Визуализация", unit="×"),
        ), result_type="DETAIL", use_cases=("Изучение периодических деталей выбранного масштаба",),
        limitations=("Края полосы плавные Gaussian, а не резкий идеальный обрез.",
                     "Нужна нижняя граница строго меньше верхней."),
        presets=(dict(name_ru="Мелкие детали", parameters=dict(low_percent=30, high_percent=80)),
                 dict(name_ru="Средние масштабы", parameters=dict(low_percent=8, high_percent=35))),
    ),
    Method("fft_notch_reject", "FFT: подавление частотной пары", "Парная Gaussian-режекция по ±(fx,fy), для периодического шума.",
        "Частотная обработка", s07_fft.notch_reject, (
            f("frequency_x", "Частота X от Найквиста", 35, -90, 90, 1,
              "Координата пика в FFT, горизонтальная ось, циклы/px относительно 0,5.", group="Пик спектра", unit="%"),
            f("frequency_y", "Частота Y от Найквиста", 0, -90, 90, 1,
              "Координата пика в FFT, вертикальная ось.", group="Пик спектра", unit="%"),
            f("width_percent", "Ширина подавления σ", 3, 0.5, 20, 0.5, group="Подавление", unit="%"),
            f("strength", "Глубина", 1, 0, 1, 0.05, group="Подавление", unit="×"),
        ), use_cases=("Удаление известного периодического сигнала на спектре изображения",),
        limitations=("Координаты пиков выбираются вручную по спектру, интерактивная установка ещё не реализована.",
                     "Указание неверной частоты может удалить полезную текстуру.",
                     "Нельзя подавлять нулевую частоту (DC)."),
        presets=(dict(name_ru="Горизонтальный пик", parameters=dict(frequency_x=35, frequency_y=0)),
                 dict(name_ru="Вертикальный пик", parameters=dict(frequency_x=0, frequency_y=35))),
    ),

    # S08. Local feature and geometry analysis: all measurements in pixels.
    Method("harris_corners", "Углы Harris", "Угловой отклик Harris с порогом и подавлением близких максимумов.",
        "Ключевые точки", s08.harris_corners, (
            integer("max_keypoints", "Максимум точек", 200, 10, 1000, 10, group="Отображение"),
            integer("block_size", "Окно производных", 3, 2, 7, group="Детектор", unit="px"),
            integer("aperture_size", "Размер Sobel (нечётный)", 3, 3, 7, 2, group="Детектор", unit="px"),
            f("k", "Коэффициент Harris k", 0.04, 0.02, 0.10, 0.005, group="Детектор"),
            f("quality", "Минимальный отклик (доля)", 0.01, 0.001, 0.3, 0.001, group="Отбор"),
            integer("min_distance", "Минимальная дистанция", 7, 1, 50, group="Отбор", unit="px"),
        ), result_type="OVERLAY", use_cases=("Структурные углы: платы, документы, геометрические фигуры",),
        limitations=("Harris не распознаёт объекты; результат зависит от масштаба и порога.",),
        presets=(dict(name_ru="Точные углы", parameters=dict(quality=0.05, min_distance=10)),
                 dict(name_ru="Много точек", parameters=dict(quality=0.005, min_distance=3))),
    ),
    Method("shi_tomasi_corners", "Углы Shi–Tomasi", "Поиск сильных углов по минимальному собственному значению матрицы градиентов.",
        "Ключевые точки", s08.shi_tomasi_corners, (
            integer("max_keypoints", "Максимум углов", 200, 10, 1000, 10),
            f("quality", "Качество", 0.01, 0.001, 0.3, 0.001),
            integer("min_distance", "Минимальная дистанция", 7, 1, 50, unit="px"),
            integer("block_size", "Размер окна", 3, 3, 9, unit="px"),
        ), result_type="OVERLAY", use_cases=("Поиск точек для трекинга и регистрации изображений",),
        limitations=("Не сопоставляет кадры сам по себе.",),
        presets=(dict(name_ru="Отбор надёжных", parameters=dict(quality=0.08, min_distance=10)),),
    ),
    Method("fast_features", "FAST: ключевые точки", "Высокоскоростной детектор углов FAST с подавлением немаксимумов.",
        "Ключевые точки", s08.fast_features, (
            integer("max_keypoints", "Максимум точек", 350, 10, 1500, 10),
            integer("threshold", "Порог яркости", 20, 1, 100, unit="ур."),
            boolean("nonmax", "Подавлять соседние максимумы", True),
        ), result_type="OVERLAY", use_cases=("Быстрая диагностика углов на текстурных сценах",),
        limitations=("FAST сам по себе не вычисляет дескрипторы для сопоставления.",),
        presets=(dict(name_ru="Чувствительно", parameters=dict(threshold=10)),
                 dict(name_ru="Надёжнее", parameters=dict(threshold=35))),
    ),
    Method("orb_features", "ORB: точки и дескрипторы", "Масштабные ключевые точки ORB с бинарными дескрипторами.",
        "Ключевые точки", s08.orb_features, (
            integer("max_keypoints", "Максимум точек", 500, 50, 1500, 50),
            f("scale_factor", "Шаг пирамиды", 1.2, 1.1, 1.8, 0.05),
            integer("levels", "Уровней пирамиды", 8, 1, 12),
            integer("fast_threshold", "FAST-порог", 20, 1, 100),
        ), result_type="OVERLAY", use_cases=("Поиск признаков для последующего сопоставления двух кадров",),
        limitations=("Количество точек ограничено качеством/текстурой сцены.",),
        presets=(dict(name_ru="Больше деталей", parameters=dict(max_keypoints=900, fast_threshold=12)),),
    ),
    Method("akaze_features", "AKAZE: ключевые точки", "Нелинейное масштабное пространство AKAZE; бинарные дескрипторы M-LDB.",
        "Ключевые точки", s08.akaze_features, (
            integer("max_keypoints", "Показать максимум", 400, 50, 1000, 50),
            f("threshold", "Порог отклика", 0.001, 0.0001, 0.02, 0.0001),
        ), result_type="OVERLAY", use_cases=("Локальные особенности объектов при смене масштаба",),
        limitations=("Вычисление медленнее FAST; кадр должен содержать текстуру.",),
        presets=(dict(name_ru="Детально", parameters=dict(threshold=0.0003)),),
    ),
    Method("sift_features", "SIFT: масштабные признаки", "SIFT-ключевые точки и 128-мерные дескрипторы для сопоставления.",
        "Ключевые точки", s08.sift_features, (
            integer("max_keypoints", "Максимум точек", 400, 50, 1000, 50),
            f("contrast_threshold", "Порог контраста", 0.04, 0.005, 0.2, 0.005),
            f("edge_threshold", "Порог ребра", 10, 2, 30, 1),
        ), result_type="OVERLAY", use_cases=("Текстурные объекты, исследование устойчивых точек к изменению масштаба",),
        limitations=("Требуется OpenCV с поддержкой SIFT; детектор не выполняет распознавание объектов.",),
        presets=(dict(name_ru="Низкий контраст", parameters=dict(contrast_threshold=0.015)),),
    ),
    Method("hough_lines", "Хафф: отрезки прямых", "Вероятностный HoughLinesP после Canny; длины и координаты в пикселях.",
        "Геометрические объекты", s08.hough_lines, (
            integer("canny_low", "Canny: нижний порог", 70, 0, 254, group="Границы"),
            integer("canny_high", "Canny: верхний порог", 160, 1, 255, group="Границы"),
            integer("votes", "Голоса Хаффа", 45, 5, 200, group="Детектор"),
            integer("min_line_length", "Мин. длина", 35, 2, 500, group="Детектор", unit="px"),
            integer("max_line_gap", "Макс. разрыв", 10, 0, 100, group="Детектор", unit="px"),
            integer("max_lines", "Показать отрезков", 80, 1, 300, group="Отображение"),
        ), result_type="OVERLAY", use_cases=("Поиск прямых кромок, линий разметки и деталей конструкции",),
        limitations=("Пересечения и разрывы могут давать несколько отрезков для одного объекта.",),
        presets=(dict(name_ru="Длинные границы", parameters=dict(min_line_length=100, votes=70)),),
    ),
    Method("hough_circles", "Хафф: окружности", "Детектор Hough Gradient с радиусом, расстоянием и порогом аккумулятора.",
        "Геометрические объекты", s08.hough_circles, (
            integer("min_distance", "Мин. дистанция центров", 25, 5, 150, unit="px"),
            integer("canny_high", "Canny: верхний порог", 120, 20, 255),
            integer("accumulator_threshold", "Порог центра", 25, 5, 100),
            integer("min_radius", "Радиус: минимум", 5, 1, 300, unit="px"),
            integer("max_radius", "Радиус: максимум", 80, 2, 500, unit="px"),
            integer("max_circles", "Показать окружностей", 60, 1, 150),
        ), result_type="OVERLAY", use_cases=("Поиск монет, дисков, отверстий и круглых деталей",),
        limitations=("Частичные окружности и текстура могут вызвать ложные срабатывания; радиусы даны в px.",),
        presets=(dict(name_ru="Мелкие круги", parameters=dict(min_radius=3, max_radius=35)),
                 dict(name_ru="Крупные круги", parameters=dict(min_radius=25, max_radius=150))),
    ),
    Method("shape_analysis", "Формы: площади и центры", "Внешние контуры после Otsu, центры масс, площади и приблизительные типы фигур.",
        "Геометрические объекты", s08.shape_analysis, (
            boolean("foreground_dark", "Тёмные фигуры на светлом фоне", False),
            integer("min_area", "Мин. площадь", 80, 1, 100000, group="Фильтр", unit="px²"),
            f("epsilon_percent", "Упрощение контура", 2, 0.2, 8, 0.2,
              "Процент от периметра; меняет классификацию фигур.", group="Классификация", unit="%"),
            integer("max_objects", "Показать объектов", 50, 1, 200, group="Отображение"),
        ), result_type="OVERLAY", use_cases=("Подсчёт и измерение простых геометрических фигур",),
        limitations=("Площади измеряются в px²; окружность определяется по круглоте эвристически.",
                     "Для сложных фотографий нужен отдельный шаг очистки/сегментации."),
        presets=(dict(name_ru="Чёрные силуэты", parameters=dict(foreground_dark=True, min_area=100)),),
    ),

    # S08 (part 2): paired images. B is always transformed into coordinates of A.
    Method("match_orb", "ORB: совпадения двух фото",
        "Поиск общих характерных точек на фото A и B: ORB, ratio test, взаимная проверка и RANSAC.",
        "Сопоставление изображений", s08_match.match_features, (
            integer("max_features", "Максимум точек", 1200, 200, 2000, 100, group="Детектор"),
            f("ratio", "Порог Lowe", 0.75, 0.55, 0.9, 0.01,
              "Чем меньше, тем строже отбор соседних дескрипторов.", group="Сопоставление"),
            boolean("mutual", "Взаимное соответствие", True, group="Сопоставление"),
            f("ransac_threshold", "Допуск RANSAC, px", 3.0, 0.5, 10.0, 0.5, group="Геометрия"),
            integer("max_matches", "Показать линий", 120, 10, 300, 10, group="Визуализация"),
            boolean("inliers_only", "Только согласованные линии", True, group="Визуализация"),
        ), result_type="OVERLAY", input_types=("IMAGE", "REFERENCE_IMAGE"),
        use_cases=("Найти общие участки и оценить возможность регистрации двух фотографий",),
        limitations=("Слабая фактура, повторяющийся узор, движение объектов снижают надёжность.",
                     "Линии совпадений ещё не доказывают, что изображения одной сцены."),
        presets=(dict(name_ru="Строгий поиск", parameters=dict(ratio=0.66, mutual=True)),)),
    Method("match_akaze", "AKAZE: совпадения двух фото",
        "Сопоставление двух фотографий по бинарным AKAZE дескрипторам с проверкой RANSAC.",
        "Сопоставление изображений", partial(s08_match.match_features, detector="akaze"), (
            integer("max_features", "Максимум точек", 1200, 200, 2000, 100),
            f("ratio", "Порог Lowe", 0.75, 0.55, 0.9, 0.01),
            boolean("mutual", "Взаимное соответствие", True),
            f("ransac_threshold", "Допуск RANSAC, px", 3.0, 0.5, 10.0, 0.5),
            integer("max_matches", "Показать линий", 120, 10, 300, 10),
            boolean("inliers_only", "Только согласованные линии", True),
        ), result_type="OVERLAY", input_types=("IMAGE", "REFERENCE_IMAGE"),
        limitations=("Не определяет семантические объекты; надёжен только при достаточном числе совпадений.",)),
    Method("match_sift", "SIFT: совпадения двух фото",
        "Сопоставление локальных SIFT-признаков с отношением ближайших соседей и RANSAC.",
        "Сопоставление изображений", partial(s08_match.match_features, detector="sift"), (
            integer("max_features", "Максимум точек", 1200, 200, 2000, 100),
            f("ratio", "Порог Lowe", 0.75, 0.55, 0.9, 0.01),
            boolean("mutual", "Взаимное соответствие", True),
            f("ransac_threshold", "Допуск RANSAC, px", 3.0, 0.5, 10.0, 0.5),
            integer("max_matches", "Показать линий", 120, 10, 300, 10),
            boolean("inliers_only", "Только согласованные линии", True),
        ), result_type="OVERLAY", input_types=("IMAGE", "REFERENCE_IMAGE"),
        limitations=("Требует OpenCV с поддержкой SIFT; вычисляется медленнее ORB.",)),
    Method("align_homography", "Гомография: выровнять фото B по A",
        "По согласованным точкам ищет проективное преобразование, накладывает или выравнивает B на A.",
        "Сопоставление изображений", s08_match.align_homography, (
            select("detector", "Дескрипторы", "orb", ("orb", "akaze", "sift"), group="Детектор"),
            integer("max_features", "Максимум точек", 1500, 200, 2000, 100, group="Детектор"),
            f("ratio", "Порог Lowe", 0.75, 0.55, 0.9, 0.01, group="Сопоставление"),
            boolean("mutual", "Взаимное соответствие", True, group="Сопоставление"),
            f("ransac_threshold", "Допуск RANSAC, px", 3.0, 0.5, 10.0, 0.5, group="Геометрия"),
            integer("min_inliers", "Минимум inliers", 10, 4, 80, group="Геометрия"),
            f("min_inlier_ratio", "Минимальная доля inliers", 0.35, 0.2, 0.9, 0.05, group="Геометрия"),
            select("mode", "Выход", "aligned", ("aligned", "overlay", "difference"),
                   "aligned — выровненное B с прозрачным краем, overlay — наложение, difference — модуль разницы.", group="Результат"),
            f("alpha", "Непрозрачность B", 0.5, 0.0, 1.0, 0.05,
              "Используется только в режиме overlay.", group="Результат"),
        ), result_type="OVERLAY", input_types=("IMAGE", "REFERENCE_IMAGE"),
        use_cases=("Совмещение фото плоских документов, стен, поверхностей и панорам без сильного параллакса",),
        limitations=("Гомография описывает плоскую сцену или вращение камеры; не выравнивает произвольную 3D-сцену.",
                     "При недостатке согласованных точек метод вернёт объяснимую ошибку, а не случайное преобразование.",
                     "Зоны, отсутствующие в фото B, остаются прозрачными, а не дорисовываются."),
        presets=(dict(name_ru="Сопоставить строго", parameters=dict(ratio=0.66, min_inlier_ratio=0.5)),
                 dict(name_ru="Проверить наложение", parameters=dict(mode="overlay", alpha=0.5)),
                 dict(name_ru="Карта разницы", parameters=dict(mode="difference"))),
    ),

    # S11: paired, pixel-aligned reference comparisons (not subjective quality scores).
    Method("compare_quality", "Сравнить качество A и B: MSE, PSNR, SSIM",
        "Пиксельные метрики одинаковых по размеру изображений A и B без автоматического выравнивания.",
        "Сравнение и метрики", s11.compare_quality, (),
        result_type="ANALYSIS", input_types=("IMAGE", "REFERENCE_IMAGE"),
        use_cases=("Проверить реконструкцию или изменение относительно эталона B",),
        limitations=("A и B должны иметь абсолютно одинаковый размер и геометрию.",
                     "При совпадении PSNR не определён как конечное число (интерпретируется как бесконечность).",
                     "MSE/PSNR/SSIM не определяют субъективную красоту фото."),
    ),
    Method("difference_heatmap", "Карта отличий A и B",
        "Пороговая карта абсолютных попиксельных отличий с метриками MSE, PSNR и SSIM.",
        "Сравнение и метрики", s11.difference_heatmap, (
            integer("threshold", "Игнорировать отклонения меньше", 5, 0, 120,
                    description="Среднее абсолютное отличие RGB; меньше порога — чёрный пиксель."),
            f("intensity", "Усиление разницы", 2.0, 0.1, 10.0, 0.1,
              "Только визуальное усиление, метрики вычисляются по исходным данным."),
            select("view", "Вид карты", "heatmap", ("heatmap", "gray", "overlay"),
                   "heatmap — псевдоцвет, gray — чёрно-белая, overlay — поверх фото A."),
        ), result_type="OVERLAY", input_types=("IMAGE", "REFERENCE_IMAGE"),
        limitations=("A и B должны иметь одинаковое разрешение и быть совмещены.",
                     "Псевдоцвет отражает отличие значений пикселей, а не температуру."),
        presets=(dict(name_ru="Мелкие отличия", parameters=dict(threshold=2, intensity=4.0)),
                 dict(name_ru="Крупные отличия", parameters=dict(threshold=20, intensity=2.0))),
    ),

    # S09: documents and OCR. Same generic multipart endpoint; OCR also returns text metadata.
    Method("document_borders", "Найти границы листа", "Четыре угла найденного документа наносятся на исходную фотографию.",
           "Документы и сканы", doc09.document_borders, (
               f("min_area_percent", "Минимальная площадь", 15, 5, 85, 1, group="Контур", unit="%"),
           ), result_type="OVERLAY", use_cases=("Проверка автоматического обнаружения границ бумаги",),
           limitations=("Для слабоконтрастных и перекрытых листов используйте ручной выбор углов.",)),
    Method("document_perspective", "Исправить перспективу листа", "Развёртка листа по четырём углам в прямоугольник.",
           "Документы и сканы", doc09.perspective_document, DOC_BOUNDARY,
           use_cases=("Фото документа, сделанное под углом",),
           limitations=("Не исправляет изгиб книжных страниц. При ошибочном контуре переключитесь на ручные углы.",)),
    Method("document_deskew", "Выровнять наклон текста", "Оценивает наклон протяжённых строк и поворачивает изображение.",
           "Документы и сканы", doc09.deskew_document, (
               f("max_angle", "Максимальный наклон", 12, 1, 25, 1, group="Выравнивание", unit="°"),
           ), use_cases=("Листы с небольшим поворотом текста",),
           limitations=("Если достоверных линий не найдено, изображение остаётся без поворота.",)),
    Method("document_shadows", "Убрать тени и фон листа", "Компенсация неравномерного освещения в пространстве LAB.",
           "Документы и сканы", doc09.shadow_clean, (
               f("strength", "Сила компенсации", 0.85, 0, 1, 0.05, group="Освещение"),
               integer("blur_radius", "Масштаб тени (σ)", 41, 8, 100, 2,
                       "Пространственный масштаб изменения освещённости.", group="Освещение", unit="px"),
           ), limitations=("Может осветлить фон и уменьшить контраст светлых чернил; не восстанавливает засвеченный текст.",)),
    Method("document_binarization", "Бинаризация документа", "Печать чёрным на белом: Otsu либо локальный порог.",
           "Документы и сканы", doc09.document_threshold, (
               select("mode", "Алгоритм", "adaptive_gaussian", ("adaptive_gaussian", "adaptive_mean", "otsu"), group="Порог"),
               integer("block_size", "Локальное окно (нечётное)", 31, 3, 101, 2, group="Порог", unit="px"),
               f("c", "Смещение порога C", 12, -30, 30, 1, group="Порог"),
               boolean("invert", "Инвертировать результат"),
           ), result_type="MASK", use_cases=("Подготовка чёрно-белого скана и текста",),
           limitations=("Слишком высокий C может стереть тонкие чернила; Otsu хуже при неравномерном фоне.",)),
    Method("document_text_enhance", "Усилить читаемость текста", "Подавление цветового шума и ограниченное повышение резкости.",
           "Документы и сканы", doc09.enhance_text, (
               f("sharpen", "Усиление резкости", 1, 0, 2, 0.1, group="Текст"),
               f("denoise", "Подавление шума", 2, 0, 10, 0.5, group="Текст"),
           ), limitations=("Чрезмерное повышение резкости создаёт ореолы; расплывчатые буквы не восстанавливаются.",)),
    Method("document_text_regions", "Области вероятного текста", "Эвристическое выделение прямоугольных блоков; это не распознавание букв.",
           "Документы и сканы", doc09.text_regions, (
               integer("min_area", "Мин. площадь блока", 80, 20, 5000, 10, group="Фильтр областей", unit="px²"),
               integer("max_regions", "Макс. блоков", 60, 1, 150, 1, group="Фильтр областей"),
               select("mode", "Вид результата", "overlay", ("overlay", "mask"), group="Результат"),
           ), result_type="OVERLAY", limitations=("Блоки являются кандидатами, а не доказанными текстовыми регионами.",)),
    Method("document_scan", "Скан документа (полный цикл)",
           "Поиск/выбор углов → перспектива → компенсация теней → цветной, серый либо бинарный скан.",
           "Документы и сканы", doc09.document_scan, DOC_BOUNDARY + (
               select("color_mode", "Режим скана", "bw", ("bw", "gray", "color"), group="Преобразование"),
               boolean("deskew_after_warp", "Уточнить наклон после развёртки", True, group="Преобразование"),
               f("shadow_strength", "Компенсация теней", 0.8, 0, 1, 0.05, group="Преобразование"),
               integer("threshold_block", "Окно порога (нечётное)", 31, 3, 101, 2, group="Чёрно-белый режим", unit="px"),
               f("threshold_c", "Смещение порога", 12, -30, 30, 1, group="Чёрно-белый режим"),
           ), result_type="SCAN", use_cases=("Фото бумажного листа → скан с исправленной перспективой",),
           limitations=("Автоматический контур может не сработать на сложном фоне. Ручной режим позволяет указать 4 угла.",),
           presets=(dict(name_ru="Бумажный документ", parameters={"color_mode": "bw", "shadow_strength": 0.8}),
                    dict(name_ru="Цветные документы", parameters={"color_mode": "color", "shadow_strength": 0.4}),
                    dict(name_ru="Серый скан", parameters={"color_mode": "gray", "shadow_strength": 0.7}))),
    Method("ocr_extract_text", "OCR: распознать текст", "Tesseract OCR: текст, уверенность и рамки слов; можно скопировать результат.",
           "Распознавание текста OCR", ocr09.ocr_document, (
               select("language", "Язык", "eng", ("eng", "rus", "rus+eng"),
                      "Необходимы соответствующие языковые пакеты Tesseract.", group="Распознавание"),
               integer("page_mode", "Макет страницы PSM", 6, 3, 11, 1,
                       "3 — автоматическая страница, 6 — один блок, 11 — разрозненные слова.", group="Распознавание"),
               f("confidence_threshold", "Мин. уверенность", 40, 0, 95, 5,
                 "Отбрасывает слова ниже порога. Не является гарантией правильности.", group="Распознавание", unit="%"),
               select("preprocess", "Подготовка", "adaptive", ("adaptive", "otsu", "gray"), group="Предобработка"),
               boolean("show_boxes", "Рамки распознанных слов", True, group="Результат"),
           ), result_type="OCR", use_cases=("Извлечение текста из сканов и снимков печатных документов",),
           limitations=("Для Windows отдельно устанавливается Tesseract OCR и языковые traineddata.",
                        "OCR не гарантирует точности на рукописном, мелком или размытом тексте.",)),

    # S10: photographic pipelines record each applied step in image.info / API.
    Method("auto_photo_fix", "Автоулучшение фото (по шагам)",
        "Тени → яркие тона → LAB CLAHE → шум → цвет → резкость; журнал этапов на результате.",
        "Фотоулучшение", s10.auto_photo_fix, (
            f("strength", "Сила тональной коррекции", .65, 0, 1, .05, group="Тон"),
            f("noise_suppression", "Подавление шума", .25, 0, 1, .05, group="Детали"),
            f("color_balance", "Насыщенность", .35, 0, 1, .05, group="Цвет"),
            f("sharpening", "Резкость", .35, 0, 1, .05, group="Детали"),
        ), result_type="PIPELINE", use_cases=("Быстро улучшить умеренно тусклые снимки",),
        limitations=("Это эвристический набор операций, а не оценка идеального результата.",
                     "Засвеченные или смазанные исходные детали восстановить нельзя.",
                     "Обработка ограничена четырьмя миллионами пикселей."),
        presets=(dict(name_ru="Бережно", parameters=dict(strength=.35, noise_suppression=.15, color_balance=.2, sharpening=.15)),
                 dict(name_ru="Выразительнее", parameters=dict(strength=.85, noise_suppression=.3, color_balance=.6, sharpening=.55)))),
    Method("night_photo_fix", "Ночное фото: осветлить и очистить",
        "Сначала сглаживание цветового шума, затем коррекция теней, CLAHE и резкость.",
        "Фотоулучшение", s10.night_photo_fix, (
            f("strength", "Осветление теней", .65, 0, 1, .05),
            f("noise_suppression", "Шумоподавление", .65, 0, 1, .05),
            f("sharpening", "Резкость", .2, 0, 1, .05),
        ), result_type="PIPELINE", limitations=("Может проявлять шум и полосы при сильном осветлении.",
                     "Не возвращает информацию, отсутствующую в исходной тёмной фотографии.",
                     "Лимит 4 млн пикселей."),
        presets=(dict(name_ru="Тихие тени", parameters=dict(strength=.4, noise_suppression=.8, sharpening=.1)),
                 dict(name_ru="Светлее", parameters=dict(strength=.9, noise_suppression=.75)))),
    Method("landscape_photo_fix", "Пейзаж: контраст и цвет",
        "Сжатие ярких тонов, умеренный локальный контраст, чёткость и насыщенность.",
        "Фотоулучшение", s10.landscape_photo_fix, (
            f("strength", "Контраст и яркие тона", .65, 0, 1, .05),
            f("clarity", "Локальная чёткость", .5, 0, 1.5, .05),
            f("saturation", "Насыщенность", .35, 0, 1.5, .05),
        ), result_type="PIPELINE", limitations=("Эвристика не распознаёт небо или природу по семантике.",
                   "Большие значения могут создать ореолы и чрезмерный цвет. Лимит 4 млн пикселей."),
        presets=(dict(name_ru="Натурально", parameters=dict(strength=.4, clarity=.3, saturation=.2)),
                 dict(name_ru="Выразительно", parameters=dict(strength=.85, clarity=.8, saturation=.7)))),
    Method("shadow_recovery", "Осветлить тени", "Усиливает затемнённые области по яркости без смены геометрии.",
        "Фотоулучшение", s10.shadow_recovery, (
            f("strength", "Осветление", .5, 0, 1, .05),
            f("pivot", "Граница теней", .55, .2, .85, .05, "Относительная яркость от 0 до 1."),
        ), limitations=("Не восстанавливает отсутствующие данные из полностью чёрных участков.",)),
    Method("highlight_recovery", "Смягчить пересвет", "Сжимает яркие тона, не восстанавливая потерянные данные сенсора.",
        "Фотоулучшение", s10.highlight_recovery, (
            f("strength", "Сжатие", .5, 0, 1, .05),
            f("pivot", "Граница ярких тонов", .65, .3, .9, .05),
        ), limitations=("Засвеченные пиксели не содержат деталей, которые можно восстановить." ,)),
    Method("clarity_filter", "Чёткость: локальный контраст", "Усиление средних пространственных частот в яркости LAB.",
        "Фотоулучшение", s10.clarity_filter, (
            f("strength", "Интенсивность", .4, 0, 1.5, .05),
            f("radius", "Масштаб деталей", 3, .5, 12, .5, unit="px"),
        ), limitations=("Может проявлять шум и создавать ореолы вокруг ярких границ.",)),
    Method("sepia_effect", "Сепия", "Классическое тёплое тонирование; интенсивность регулируется.",
        "Художественные эффекты", s10.sepia, (
            f("strength", "Интенсивность", .85, 0, 1, .05),
        ), presets=(dict(name_ru="Нежно", parameters=dict(strength=.4)),
                   dict(name_ru="Классика", parameters=dict(strength=1.0)))),
    Method("posterize_effect", "Постеризация", "Квантование каналов RGB до заданного количества уровней.",
        "Художественные эффекты", s10.posterize_effect, (
            integer("levels", "Уровней на канал", 5, 2, 32),
            f("strength", "Интенсивность", 1, 0, 1, .05),
        ), limitations=("Уменьшение уровней необратимо теряет градации цвета.",)),
    Method("pencil_sketch", "Карандашный рисунок", "Имитация графитового штриха по инвертированной яркости.",
        "Художественные эффекты", s10.pencil_sketch, (
            f("blur_sigma", "Масштаб штриха σ", 7, 1, 20, .5, unit="px"),
            f("strength", "Интенсивность", 1, 0, 1, .05),
        ), limitations=("Это стилизация, а не извлечение настоящих карандашных линий. Лимит 4 млн пикселей.",)),
    Method("cartoon_effect", "Мультяшный эффект", "Билатеральное сглаживание → дискретизация цветов → линии Canny.",
        "Художественные эффекты", s10.cartoon_effect, (
            integer("levels", "Уровни палитры", 6, 2, 16),
            integer("edge_threshold", "Чувствительность линий", 75, 20, 250),
            f("strength", "Интенсивность", 1, 0, 1, .05),
        ), limitations=("Может убрать мелкие текстуры и создать тёмные контуры. Лимит 4 млн пикселей.",)),
    Method("vignette_effect", "Виньетка", "Плавное затемнение ближе к краям кадра.",
        "Художественные эффекты", s10.vignette_effect, (
            f("strength", "Затемнение", .55, 0, 1, .05),
            f("radius", "Радиус светлой области", .8, .15, 1.2, .05),
        ), limitations=("Меняет освещённость краёв; не имитирует физически точную оптику." ,)),
    Method("apply_colormap", "Псевдоцвет: карта яркости", "Визуализирует яркость снимка палитрой; это не температура.",
        "Цветовые карты", s10.apply_colormap, (
            select("palette", "Палитра", "viridis", ("viridis", "plasma", "inferno", "magma", "jet", "hot", "turbo"),
                   "Цвет кодирует интенсивность входного снимка, а не физическую величину."),
            integer("low", "Нижняя граница", 0, 0, 254),
            integer("high", "Верхняя граница", 255, 1, 255),
            boolean("invert", "Инвертировать яркость"),
            f("strength", "Наложение псевдоцвета", 1, 0, 1, .05),
        ), result_type="COLORMAP", limitations=("Псевдоцвет не означает измерение температуры, глубины или химического состава.",
                 "Палитры не калиброваны в физических единицах."),
        presets=(dict(name_ru="Viridis", parameters=dict(palette="viridis")),
                 dict(name_ru="Инфракрасная стилизация", parameters=dict(palette="inferno")),
                 dict(name_ru="Контрастный JET", parameters=dict(palette="jet")))),
    Method("microscope_contrast", "Контраст микроснимка (исследовательский)",
        "Небольшое медианное сглаживание → CLAHE по яркости LAB.",
        "Научная обработка", s10.microscope_contrast, (
            f("strength", "Локальный контраст", .7, 0, 1, .05),
            f("clip_limit", "Предел CLAHE", 2, 1, 5, .25),
            f("denoise", "Сглаживание", .25, 0, 1, .05),
        ), result_type="PIPELINE", limitations=("Только визуальная предобработка, не медицинская диагностика.",
                "Может изменить визуальную выраженность структур; для измерений храните оригинал. Лимит 4 млн пикселей.",)),
    Method("particle_analysis", "Частицы: количество и площади (px²)",
        "Бинарный порог → связные компоненты → рамки и площади в пикселях.",
        "Научная обработка", s10.particle_analysis, (
            integer("threshold", "Порог яркости", 127, 0, 255),
            boolean("invert", "Тёмные частицы на светлом"),
            integer("min_area", "Мин. площадь", 25, 1, 100000, unit="px²"),
            integer("max_objects", "Показать не более", 100, 1, 300),
        ), result_type="OVERLAY", limitations=("2D площадь в пикселях: нет калибровки масштаба или идентификации клеток.",
                 "Не медицинская диагностика; порог и фон влияют на подсчёт. Лимит 4 млн пикселей.")),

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
    if method_id in ("gaussian_filter", "median_filter", "bilateral_filter", "box_blur",
                     "erosion", "dilation", "opening", "closing", "morph_gradient",
                     "sobel_edges", "laplacian_edges"):
        key = "diameter" if method_id == "bilateral_filter" else "kernel_size"
        if parameters[key] % 2 != 1:
            raise InvalidParameters(f"{key}: размер ядра должен быть нечётным")
    if method_id in ("otsu_threshold", "canny_edges"):
        if parameters["blur_size"] % 2 != 1:
            raise InvalidParameters("blur_size: размер размытия должен быть нечётным")
    if method_id in ("adaptive_mean_threshold", "adaptive_gaussian_threshold"):
        if parameters["block_size"] % 2 != 1:
            raise InvalidParameters("block_size: размер окна должен быть нечётным")
    if method_id == "canny_edges":
        if parameters["aperture_size"] % 2 != 1:
            raise InvalidParameters("aperture_size: ядро Canny должно быть нечётным")
        if parameters["low_threshold"] >= parameters["high_threshold"]:
            raise InvalidParameters("Нижний порог Canny должен быть меньше верхнего")
    if method_id in ("connected_components", "remove_small_objects", "fill_holes", "region_growing"):
        if parameters["connectivity"] not in (4, 8):
            raise InvalidParameters("connectivity: допустимы только 4 или 8")
    if method_id == "color_mask_hsv":
        if (parameters["saturation_min"] > parameters["saturation_max"] or
                parameters["value_min"] > parameters["value_max"]):
            raise InvalidParameters("HSV: минимум S/V не может превышать максимум")
    if method_id == "grabcut_foreground":
        if (parameters["rect_left"] >= parameters["rect_right"] or
                parameters["rect_top"] >= parameters["rect_bottom"] or
                parameters["rect_right"] - parameters["rect_left"] < 2 or
                parameters["rect_bottom"] - parameters["rect_top"] < 2):
            raise InvalidParameters("GrabCut: прямоугольник должен иметь площадь и сторону не менее 2%")
    if method_id == "watershed_split" and parameters["kernel_size"] % 2 != 1:
        raise InvalidParameters("Размер ядра watershed должен быть нечётным")
    if method_id == "fft_band_pass" and parameters["low_percent"] >= parameters["high_percent"]:
        raise InvalidParameters("FFT: нижняя граница полосы должна быть меньше верхней")
    if method_id == "harris_corners" and parameters["aperture_size"] not in (3, 5, 7):
        raise InvalidParameters("Размер Sobel для Harris должен быть 3, 5 или 7")
    if method_id == "hough_lines" and parameters["canny_low"] >= parameters["canny_high"]:
        raise InvalidParameters("Нижний порог Canny должен быть меньше верхнего")
    if method_id == "hough_circles" and parameters["min_radius"] >= parameters["max_radius"]:
        raise InvalidParameters("Минимальный радиус должен быть меньше максимального")
    if method_id == "fft_notch_reject" and (
            parameters["frequency_x"] ** 2 + parameters["frequency_y"] ** 2 < 25):
        raise InvalidParameters("FFT: центр режекции должен быть дальше 5% от нулевой частоты")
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
    if method_id == "white_balance":
        if not isinstance(parameters["neutral_hex"], str) or not color_balance._HEX.fullmatch(parameters["neutral_hex"]):
            raise InvalidParameters("Нейтральный цвет должен быть в формате #RRGGBB")
    if method_id == "auto_white_balance":
        if parameters["min_luma"] >= parameters["max_luma"]:
            raise InvalidParameters("Минимальная яркость нейтрального участка должна быть меньше максимальной")
    if method_id in ("document_binarization", "document_scan"):
        k = "block_size" if method_id == "document_binarization" else "threshold_block"
        if parameters[k] % 2 != 1:
            raise InvalidParameters(f"{k}: требуется нечётное окно")
    if method_id in ("document_perspective", "document_scan") and parameters["corner_mode"] == "manual":
        # Geometry validation also happens in document pipeline, here fail early.
        import numpy as np
        from vision.methods.documents_s09 import _valid_quad
        pts = np.float32([[parameters[x], parameters[y]] for x, y in
            (("tl_x", "tl_y"), ("tr_x", "tr_y"), ("br_x", "br_y"), ("bl_x", "bl_y"))])
        if not _valid_quad(pts, 101, 101, 0.002):
            raise InvalidParameters("Четыре ручных угла должны образовывать выпуклый четырёхугольник")
    if method_id == "apply_colormap" and parameters["low"] >= parameters["high"]:
        raise InvalidParameters("Псевдоцвет: нижняя граница должна быть меньше верхней")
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

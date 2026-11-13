"""Общий исполнитель: будущие REST, MCP и AI должны вызывать только его."""
from PIL import Image
from math import ceil, cos, radians, sin

from .registry import REGISTRY, InvalidParameters, validate_parameters
from vision.methods import color_correction


class UnknownMethod(ValueError):
    pass


def execute(image: Image.Image, method_id: str, supplied: dict | None = None,
            *, secondary_image: Image.Image | None = None):
    if method_id not in REGISTRY:
        raise UnknownMethod(f"Неизвестный метод: {method_id}")
    parameters = validate_parameters(method_id, supplied or {})
    is_pair = "REFERENCE_IMAGE" in REGISTRY[method_id].input_types
    if is_pair and secondary_image is None:
        raise InvalidParameters("Метод требует два изображения: A и B")
    if is_pair:
        # Bound both inputs and the resulting side-by-side visualization.
        if (image.width * image.height > 2_000_000
                or secondary_image.width * secondary_image.height > 2_000_000):
            raise InvalidParameters("Сопоставление: каждое изображение — не больше 2 млн пикселей")
        if min(image.size + secondary_image.size) < 40:
            raise InvalidParameters("Сопоставление: каждая сторона не меньше 40 пикселей")
        if (image.width + secondary_image.width) * max(image.height, secondary_image.height) > 8_000_000:
            raise InvalidParameters("Слишком велико суммарное полотно для визуализации совпадений")
    # NLM's 21x21 search window is expensive on a synchronous endpoint.
    if method_id == "nlm_denoise" and image.width * image.height > 2_000_000 and parameters["strength"] > 0:
        raise InvalidParameters("NLM ограничен 2 млн пикселей; уменьшите фотографию или используйте bilateral/Gaussian")
    # Contour enumeration on highly fragmented masks can create a huge list
    # before filtering. Limit synchronous contour requests independently.
    if method_id in ("contour_boxes", "contour_hulls") and image.width * image.height > 4_000_000:
        raise InvalidParameters("Поиск контуров ограничен 4 млн пикселей; уменьшите изображение")
    # Segmentation allocates multiple OpenCV/NumPy image-sized buffers.
    pixel_limits = {"kmeans_segmentation": 2_000_000, "grabcut_foreground": 1_500_000,
                    "connected_components": 4_000_000, "remove_small_objects": 4_000_000,
                    "fill_holes": 4_000_000, "region_growing": 4_000_000,
                    "watershed_split": 4_000_000, "color_mask_hsv": 6_000_000}
    if method_id == "grabcut_foreground" and min(image.size) < 16:
        raise InvalidParameters("GrabCut требует стороны изображения не менее 16 пикселей")
    # NumPy FFT promotes samples to complex128: cap memory and response latency.
    if method_id.startswith("fft_"):
        pixel_limits[method_id] = 1_000_000
    if method_id == "image_statistics":
        pixel_limits[method_id] = 4_000_000
    # S08: prohibit costly whole-frame scale-space/Hough computations for huge photos.
    if method_id in ("harris_corners", "shi_tomasi_corners", "fast_features",
                     "orb_features", "akaze_features", "sift_features", "hough_lines",
                     "hough_circles", "shape_analysis"):
        pixel_limits[method_id] = 2_000_000 if method_id in (
            "akaze_features", "sift_features", "hough_circles") else 4_000_000
    if method_id.startswith("document_") or method_id == "ocr_extract_text":
        pixel_limits[method_id] = 3_000_000 if method_id == "ocr_extract_text" else 4_000_000
    # S10: multiple full-frame buffers in CLAHE/denoising/connected components.
    for s10_key in ("auto_photo_fix", "night_photo_fix", "landscape_photo_fix",
                    "microscope_contrast", "particle_analysis", "pencil_sketch", "cartoon_effect"):
        pixel_limits[s10_key] = 4_000_000
    maximum = pixel_limits.get(method_id)
    if maximum is not None and image.width * image.height > maximum:
        raise InvalidParameters(f"Метод {method_id}: ограничение {maximum:,} пикселей; уменьшите изображение")
    # Прогнозируем размер ДО затратного ресайза/поворота и выделения памяти.
    width, height = image.size
    if method_id == "scale":
        factor = parameters["factor"]
        estimated = (max(1, round(width * factor)), max(1, round(height * factor)))
    elif method_id == "pad_image":
        fraction = parameters["margin_percent"] / 100
        estimated = (width + 2 * round(width * fraction), height + 2 * round(height * fraction))
    elif method_id == "rotate_custom":
        angle = radians(parameters["angle"])
        estimated = (ceil(abs(width * cos(angle)) + abs(height * sin(angle))) + 1,
                     ceil(abs(width * sin(angle)) + abs(height * cos(angle))) + 1)
    elif method_id == "resize":
        estimated = (parameters["width"], parameters["height"])
    else:
        estimated = (width, height)
    if estimated[0] * estimated[1] > 12_000_000:
        raise InvalidParameters("Превышен лимит 12 млн пикселей. Уменьшите размер, масштаб или поля")
    if method_id == "color_correction":
        raw = parameters.pop("color_pairs")
        if raw:
            pairs = color_correction.parse_color_pairs(raw)
        else:
            pairs = [(color_correction.parse_color(parameters.pop("Rsrc")),
                      color_correction.parse_color(parameters.pop("Rdst")))]
        parameters.pop("Rsrc", None)
        parameters.pop("Rdst", None)
        parameters["color_pairs"] = pairs
    else:
        # Имя поля API исторически отличается от аргумента Python.
        aliases = {
            "grayscale_average": {"gray_mode": "mode", "gray_invert": "invert"},
            "grayscale_weighted": {"gray_r_weight": "r_weight", "gray_g_weight": "g_weight",
                                   "gray_b_weight": "b_weight", "gray_normalize": "normalize", "gray_invert": "invert"},
            "linear_contrast": {"contrast_mode": "mode", "contrast_per_channel": "per_channel",
                                "contrast_in_min": "in_min", "contrast_in_max": "in_max",
                                "contrast_out_min": "out_min", "contrast_out_max": "out_max",
                                "contrast_clip_low": "clip_low", "contrast_clip_high": "clip_high", "contrast_invert": "invert"},
            "gamma_correction": {"gamma_gain": "gain", "gamma_offset": "offset",
                                 "gamma_channel": "channel", "gamma_invert": "invert"},
            "gray_world": {"gray_world_strength": "strength", "gray_world_max_gain": "max_gain",
                           "gray_world_statistic": "statistic", "gray_world_preserve_luminance": "preserve_luminance"},
        }
        parameters = {aliases.get(method_id, {}).get(k, k): v for k, v in parameters.items()}
    if is_pair:
        processed = REGISTRY[method_id].apply(image.copy(), secondary_image=secondary_image.copy(), **parameters)
    else:
        processed = REGISTRY[method_id].apply(image.copy(), **parameters)
    if not isinstance(processed, Image.Image) or not processed.width or not processed.height:
        raise ValueError("Алгоритм не вернул корректное изображение")
    # Общий барьер для методов, увеличивающих холст (scale/pad/rotate).
    if processed.width * processed.height > 12_000_000:
        raise InvalidParameters("Результат превышает 12 млн пикселей. Уменьшите масштаб или поля")
    return processed

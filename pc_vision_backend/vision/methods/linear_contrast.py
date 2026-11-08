from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    mode: str = "auto",
    per_channel: bool = False,
    in_min: float = 0.0,
    in_max: float = 255.0,
    out_min: float = 0.0,
    out_max: float = 255.0,
    clip_low: float = 0.0,
    clip_high: float = 0.0,
    invert: bool = False
) -> Image.Image:
    """
    Профессиональная линейная коррекция контраста.

    mode:
    - auto   -> входной диапазон определяется автоматически
    - manual -> используются in_min / in_max

    per_channel:
    - False -> общий диапазон по всему изображению
    - True  -> отдельная коррекция R/G/B каналов

    clip_low / clip_high:
    - проценты обрезки теней и светов при auto-режиме
    - например 1.0 и 1.0 отрежет 1% самых темных и 1% самых светлых значений

    out_min / out_max:
    - выходной диапазон яркости

    invert:
    - инверсия результата
    """

    rgb = pil_image.convert("RGB")
    arr = np.array(rgb, dtype=np.float32)

    mode = (mode or "auto").strip().lower()
    out_min = clamp_float(out_min, 0.0, 255.0)
    out_max = clamp_float(out_max, 0.0, 255.0)

    if out_max <= out_min:
        out_min, out_max = 0.0, 255.0

    if mode == "manual":
        corrected = stretch_manual(
            arr=arr,
            in_min=in_min,
            in_max=in_max,
            out_min=out_min,
            out_max=out_max,
            per_channel=per_channel
        )
    else:
        corrected = stretch_auto(
            arr=arr,
            out_min=out_min,
            out_max=out_max,
            clip_low=clip_low,
            clip_high=clip_high,
            per_channel=per_channel
        )

    corrected = np.clip(corrected, 0, 255)

    if invert:
        corrected = 255 - corrected

    return Image.fromarray(corrected.astype(np.uint8), mode="RGB")


def stretch_manual(
    arr: np.ndarray,
    in_min: float,
    in_max: float,
    out_min: float,
    out_max: float,
    per_channel: bool
) -> np.ndarray:
    in_min = clamp_float(in_min, 0.0, 255.0)
    in_max = clamp_float(in_max, 0.0, 255.0)

    if in_max <= in_min:
        in_min, in_max = 0.0, 255.0

    if per_channel:
        result = np.empty_like(arr)

        for c in range(3):
            result[:, :, c] = linear_map(
                arr[:, :, c],
                in_min,
                in_max,
                out_min,
                out_max
            )

        return result

    return linear_map(arr, in_min, in_max, out_min, out_max)


def stretch_auto(
    arr: np.ndarray,
    out_min: float,
    out_max: float,
    clip_low: float,
    clip_high: float,
    per_channel: bool
) -> np.ndarray:
    clip_low = clamp_float(clip_low, 0.0, 49.0)
    clip_high = clamp_float(clip_high, 0.0, 49.0)

    low_percentile = clip_low
    high_percentile = 100.0 - clip_high

    if high_percentile <= low_percentile:
        low_percentile = 0.0
        high_percentile = 100.0

    if per_channel:
        result = np.empty_like(arr)

        for c in range(3):
            channel = arr[:, :, c]
            channel_min = np.percentile(channel, low_percentile)
            channel_max = np.percentile(channel, high_percentile)

            result[:, :, c] = linear_map(
                channel,
                channel_min,
                channel_max,
                out_min,
                out_max
            )

        return result

    global_min = np.percentile(arr, low_percentile)
    global_max = np.percentile(arr, high_percentile)

    return linear_map(arr, global_min, global_max, out_min, out_max)


def linear_map(
    values: np.ndarray,
    in_min: float,
    in_max: float,
    out_min: float,
    out_max: float
) -> np.ndarray:
    if abs(in_max - in_min) < 1e-6:
        return values.copy()

    result = (values - in_min) * ((out_max - out_min) / (in_max - in_min)) + out_min
    return np.clip(result, out_min, out_max)


def clamp_float(value: float, min_value: float, max_value: float) -> float:
    try:
        value = float(value)
    except Exception:
        value = min_value

    return max(min_value, min(max_value, value))
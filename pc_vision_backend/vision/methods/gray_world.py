from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    strength: float = 1.0,
    max_gain: float = 3.0,
    statistic: str = "mean",
    preserve_luminance: bool = True
) -> Image.Image:
    """
    Gray World color correction.

    Идея метода:
    если изображение имеет правильный баланс белого, средние значения
    R, G и B каналов должны быть близки друг к другу.

    Параметры:
    - strength:
        сила коррекции от 0 до 1.
        0.0 — без изменений.
        1.0 — полная коррекция.

    - max_gain:
        ограничение усиления канала.
        Нужно, чтобы один канал не усилился слишком резко.

    - statistic:
        mean   — использовать среднее значение канала.
        median — использовать медиану канала, устойчивее к выбросам.

    - preserve_luminance:
        сохранить общую яркость изображения после коррекции.
    """

    # A grayscale image contains no per-channel cast to balance.
    if pil_image.mode in ("1", "L", "LA"):
        return pil_image.copy()
    has_alpha = "A" in pil_image.getbands() or "transparency" in pil_image.info
    alpha = pil_image.convert("RGBA").getchannel("A") if has_alpha else None
    image = pil_image.convert("RGB")
    arr = np.array(image).astype(np.float32)

    strength = clamp_float(strength, 0.0, 1.0)
    max_gain = clamp_float(max_gain, 1.0, 10.0)

    statistic = (statistic or "mean").strip().lower()

    if statistic == "median":
        r_stat = np.median(arr[:, :, 0])
        g_stat = np.median(arr[:, :, 1])
        b_stat = np.median(arr[:, :, 2])
    else:
        r_stat = np.mean(arr[:, :, 0])
        g_stat = np.mean(arr[:, :, 1])
        b_stat = np.mean(arr[:, :, 2])

    eps = 1e-6

    gray_target = (r_stat + g_stat + b_stat) / 3.0

    r_gain = gray_target / max(r_stat, eps)
    g_gain = gray_target / max(g_stat, eps)
    b_gain = gray_target / max(b_stat, eps)

    r_gain = clamp_float(r_gain, 1.0 / max_gain, max_gain)
    g_gain = clamp_float(g_gain, 1.0 / max_gain, max_gain)
    b_gain = clamp_float(b_gain, 1.0 / max_gain, max_gain)

    corrected = arr.copy()
    corrected[:, :, 0] *= r_gain
    corrected[:, :, 1] *= g_gain
    corrected[:, :, 2] *= b_gain

    corrected = np.clip(corrected, 0, 255)

    if preserve_luminance:
        original_luma = get_luminance_mean(arr)
        corrected_luma = get_luminance_mean(corrected)

        if corrected_luma > eps:
            luminance_gain = original_luma / corrected_luma
            corrected *= luminance_gain
            corrected = np.clip(corrected, 0, 255)

    result = arr * (1.0 - strength) + corrected * strength
    result = np.clip(result, 0, 255).astype(np.uint8)

    corrected_image = Image.fromarray(result, mode="RGB")
    if alpha is not None:
        corrected_image.putalpha(alpha)
    return corrected_image


def get_luminance_mean(arr: np.ndarray) -> float:
    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    luma = 0.299 * r + 0.587 * g + 0.114 * b

    return float(np.mean(luma))


def clamp_float(value, min_value: float, max_value: float) -> float:
    try:
        value = float(value)
    except Exception:
        value = min_value

    return max(min_value, min(max_value, value))
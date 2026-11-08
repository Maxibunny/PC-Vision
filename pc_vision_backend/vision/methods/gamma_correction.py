from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    gamma: float = 1.0,
    gain: float = 1.0,
    offset: float = 0.0,
    channel: str = "all",
    invert: bool = False
) -> Image.Image:
    """
    Профессиональная гамма-коррекция.

    Формула:
        result = gain * (input ^ gamma) + offset

    gamma:
    - < 1.0 -> изображение светлее
    - > 1.0 -> изображение темнее

    gain:
    - множитель результата

    offset:
    - сдвиг яркости после гаммы, в диапазоне примерно -1..1

    channel:
    - all
    - red
    - green
    - blue

    invert:
    - инверсия результата
    """

    rgb = pil_image.convert("RGB")
    arr = np.array(rgb, dtype=np.float32) / 255.0

    gamma = safe_float(gamma, 1.0)
    gain = safe_float(gain, 1.0)
    offset = safe_float(offset, 0.0)

    gamma = max(gamma, 0.01)
    channel = (channel or "all").strip().lower()

    corrected = arr.copy()

    if channel == "red":
        corrected[:, :, 0] = apply_gamma_channel(
            corrected[:, :, 0],
            gamma,
            gain,
            offset
        )
    elif channel == "green":
        corrected[:, :, 1] = apply_gamma_channel(
            corrected[:, :, 1],
            gamma,
            gain,
            offset
        )
    elif channel == "blue":
        corrected[:, :, 2] = apply_gamma_channel(
            corrected[:, :, 2],
            gamma,
            gain,
            offset
        )
    else:
        corrected = apply_gamma_channel(
            corrected,
            gamma,
            gain,
            offset
        )

    corrected = np.clip(corrected, 0.0, 1.0)

    if invert:
        corrected = 1.0 - corrected

    result = (corrected * 255.0).astype(np.uint8)

    return Image.fromarray(result, mode="RGB")


def apply_gamma_channel(
    values: np.ndarray,
    gamma: float,
    gain: float,
    offset: float
) -> np.ndarray:
    values = np.clip(values, 0.0, 1.0)
    result = gain * np.power(values, gamma) + offset
    return np.clip(result, 0.0, 1.0)


def safe_float(value, default: float) -> float:
    try:
        return float(value)
    except Exception:
        return default
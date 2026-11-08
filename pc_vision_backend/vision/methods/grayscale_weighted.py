from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    r_weight: float = 0.299,
    g_weight: float = 0.587,
    b_weight: float = 0.114,
    normalize: bool = True,
    invert: bool = False
) -> Image.Image:
    """
    Полутоновое взвешенное изображение.

    Формула:
        gray = R * r_weight + G * g_weight + B * b_weight

    Параметры приходят из Android:
    - r_weight: вклад красного канала
    - g_weight: вклад зелёного канала
    - b_weight: вклад синего канала
    - normalize: если True, веса нормализуются так, чтобы сумма была 1
    - invert: если True, результат инвертируется
    """

    rgb = pil_image.convert("RGB")
    arr = np.array(rgb).astype(np.float32)

    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    weights = np.array(
        [r_weight, g_weight, b_weight],
        dtype=np.float32
    )

    if normalize:
        weight_sum = float(weights.sum())

        if abs(weight_sum) > 1e-6:
            weights = weights / weight_sum
        else:
            weights = np.array([0.299, 0.587, 0.114], dtype=np.float32)

    gray = r * weights[0] + g * weights[1] + b * weights[2]
    gray = np.clip(gray, 0, 255)

    if invert:
        gray = 255 - gray

    return Image.fromarray(gray.astype(np.uint8), mode="L")
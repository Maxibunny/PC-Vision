# vision/methods/linear_contrast.py
"""
linear_contrast.apply(pil_image: PIL.Image.Image) -> PIL.Image.Image

Линейная коррекция контраста (растяжение гистограммы по всему изображению).

Алгоритм:
- переводим изображение в float32
- находим ymin = min по всем каналам и пикселям, ymax = max
- если ymax == ymin, возвращаем исходное (или нули)
- корректируем: (arr - ymin) * (255 / (ymax - ymin))

Возвращает PIL.Image в режиме 'RGB'.
"""

from PIL import Image
import numpy as np


def apply(pil_image: Image.Image) -> Image.Image:
    # Конвертируем в numpy float32 (RGB)
    rgb = pil_image.convert("RGB")
    arr = np.array(rgb, dtype=np.float32)

    ymin = arr.min()
    ymax = arr.max()

    if ymax <= ymin:
        # ничего не делать — вернуть копию исходного
        return pil_image.copy()

    # Линейная нормализация к диапазону 0..255
    corrected = (arr - ymin) * (255.0 / (ymax - ymin))

    corrected = np.clip(corrected, 0, 255).astype(np.uint8)
    return Image.fromarray(corrected)

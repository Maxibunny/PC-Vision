# vision/methods/grayscale_average.py
"""
grayscale_average.apply(image: PIL.Image.Image) -> PIL.Image.Image

Полутоновое (среднее).
Метод: вычисляет среднее арифметическое трех каналов (R,G,B).

Возвращает PIL.Image в режиме 'L'.
"""

from PIL import Image
import numpy as np

def apply(pil_image: Image.Image) -> Image.Image:
    # Конвертируем PIL -> numpy (RGB)
    rgb = pil_image.convert("RGB")
    arr = np.array(rgb).astype(np.float32)  # H x W x 3

    # Извлекаем каналы
    R = arr[:, :, 0]
    G = arr[:, :, 1]
    B = arr[:, :, 2]

    # Простое среднее (в точности как в Jupyter)
    gray = ((R + G + B) / 3).astype(np.uint8)

    return Image.fromarray(gray)

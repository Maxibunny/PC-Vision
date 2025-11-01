# vision/methods/grayscale_weighted.py
"""
grayscale_weighted.apply(image: PIL.Image.Image) -> PIL.Image.Image

Полутоновое (взвешенное).
Метод: вычисляет полутоновое изображение по формуле
Y = 0.299*R + 0.587*G + 0.114*B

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

    # Взвешенная сумма (в точности как в Jupyter)
    gray = (0.299 * R + 0.587 * G + 0.114 * B).astype(np.uint8)

    return Image.fromarray(gray)

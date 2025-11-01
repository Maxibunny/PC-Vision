# vision/methods/gray_world.py
"""
gray_world.apply(pil_image: PIL.Image.Image) -> PIL.Image.Image

Метод "Серый мир" (Gray World).
Идея: усреднить яркость R/G/B каналов и привести их к одному среднему (AVG).
Используется простая коррекция масштабирующими коэффициентами:
    channel *= AVG / mean_channel

Возвращает PIL.Image в режиме 'RGB'.
"""

from PIL import Image
import numpy as np


def apply(pil_image: Image.Image) -> Image.Image:
    # Конвертируем PIL -> numpy (RGB, float32)
    rgb = pil_image.convert("RGB")
    arr = np.array(rgb, dtype=np.float32)  # H x W x 3

    # Средние по каналам (R, G, B в порядке последнего измерения)
    # NOTE: arr[..., 0] = R, arr[..., 1] = G, arr[..., 2] = B  (PIL gives RGB)
    mean_vals = arr.mean(axis=(0, 1))  # shape (3,)
    # Общий средний
    AVG = mean_vals.mean()

    # Если какая-то компонента нулевая — защитимся от деления на 0
    eps = 1e-6
    scale = AVG / (mean_vals + eps)

    # Применяем масштабирование по каналу
    arr_corrected = arr * scale.reshape((1, 1, 3))

    # Обрезаем и возвращаем PIL
    arr_corrected = np.clip(arr_corrected, 0, 255).astype(np.uint8)
    return Image.fromarray(arr_corrected)

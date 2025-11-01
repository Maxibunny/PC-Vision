# vision/methods/color_correction.py
"""
color_correction.apply(pil_image: Image.Image, Rsrc: tuple, Rdst: tuple) -> PIL.Image.Image

Метод "Коррекция с опорным цветом":
Корректирует изображение так, чтобы исходный цвет Rsrc
стал ближе к заданному целевому цвету Rdst.
"""

from PIL import Image
import numpy as np


def apply(pil_image: Image.Image, Rsrc=(0, 0, 0), Rdst=(0, 0, 0)) -> Image.Image:
    # Конвертируем в numpy
    img = np.array(pil_image.convert("RGB")).astype(np.float32)

    Rsrc = np.array(Rsrc, dtype=np.float32)
    Rdst = np.array(Rdst, dtype=np.float32)

    # Если источник или цель — нули, просто возвращаем исходное изображение
    if np.all(Rsrc == 0) or np.all(Rdst == 0):
        return Image.fromarray(img.astype(np.uint8))

    # Защита от деления на ноль
    Rsrc[Rsrc == 0] = 1.0

    # Пропорциональная коррекция
    correction = Rdst / Rsrc
    img[..., 0] *= correction[0]
    img[..., 1] *= correction[1]
    img[..., 2] *= correction[2]

    # Клиппинг и возврат в PIL.Image
    img_corrected = np.clip(img, 0, 255).astype(np.uint8)
    return Image.fromarray(img_corrected)

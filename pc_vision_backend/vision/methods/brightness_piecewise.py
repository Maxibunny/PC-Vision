# vision/methods/brightness_piecewise.py
"""
brightness_piecewise.apply(pil_image: Image.Image, points=None) -> PIL.Image.Image

Метод "Коррекция яркости (кусочно линейная)":
Этот метод позволяет ручным образом управлять яркостью.
пользователь задаёт несколько опорных точек (x, y), где x — исходная яркость, y — новая.
Система строит прямые между этими точками → формируя настраиваемую кривую яркости.
Это похоже на инструмент “Curves” в Photoshop.

Кусочно-линейная коррекция яркости.
points — список опорных точек [(x1, y1), (x2, y2), ...]
"""

from PIL import Image
import numpy as np

def apply(pil_image: Image.Image, points=None) -> Image.Image:
    if points is None:
        points = [(0, 50), (128, 200), (255, 255)]
    points = sorted(points)
    
    # Построение LUT
    lut = np.zeros(256, dtype=np.uint8)
    for i in range(256):
        for j in range(len(points) - 1):
            x1, y1 = points[j]
            x2, y2 = points[j + 1]
            if x1 <= i <= x2:
                lut[i] = np.clip(y1 + (y2 - y1) * (i - x1) / (x2 - x1), 0, 255)
                break
        else:
            lut[i] = 255 if i > points[-1][0] else 0

    # Проверяем, цветное или нет
    if pil_image.mode == "RGB":
        arr = np.array(pil_image)
        # применяем LUT для каждого канала
        corrected = np.zeros_like(arr)
        for c in range(3):
            corrected[..., c] = lut[arr[..., c]]
        return Image.fromarray(corrected)
    else:
        # ч/б
        img = np.array(pil_image.convert("L"))
        corrected = lut[img]
        return Image.fromarray(corrected)

# vision/methods/gamma_correction.py
"""
gamma_correction.apply(pil_image: Image.Image, gamma: float = 1.0) -> PIL.Image.Image

Метод "Гамма коррекция":
Гамма-коррекция используется для регулировки яркости и 
контрастности изображения, особенно чтобы 
сделать тени светлее или яркие участки темнее.
    При γ < 1 — изображение становится светлее.
    При γ > 1 — изображение становится темнее.

Гамма не изменяет линейно — она изменяет восприятие яркости, 
адаптируясь к тому, как человеческий глаз воспринимает свет.
"""

from PIL import Image
import numpy as np

def apply(pil_image: Image.Image, gamma: float = 1.0) -> Image.Image:
    img = np.array(pil_image).astype(np.float32) / 255.0
    corrected = np.power(img, gamma) * 255.0
    corrected = np.clip(corrected, 0, 255).astype(np.uint8)
    return Image.fromarray(corrected)

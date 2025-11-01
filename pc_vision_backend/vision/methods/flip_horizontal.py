# vision/methods/flip_horizontal.py
"""
flip_horizontal.apply(image: PIL.Image.Image) -> PIL.Image.Image

Переворот изображения по горизонтали.
Возвращает обработанную копию.
"""

from PIL import Image

def apply(image: Image.Image) -> Image.Image:
    return image.transpose(Image.FLIP_LEFT_RIGHT)

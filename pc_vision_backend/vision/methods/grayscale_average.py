from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    mode: str = "average",
    invert: bool = False
) -> Image.Image:
    """
    Полутоновое изображение с выбором формулы.

    mode:
    - average   -> (R + G + B) / 3
    - lightness -> (max(R,G,B) + min(R,G,B)) / 2
    - max       -> max(R,G,B)
    - min       -> min(R,G,B)

    invert:
    - False -> обычный результат
    - True  -> инверсия результата
    """

    rgb = pil_image.convert("RGB")
    arr = np.array(rgb).astype(np.float32)

    r = arr[:, :, 0]
    g = arr[:, :, 1]
    b = arr[:, :, 2]

    mode = (mode or "average").strip().lower()

    if mode == "lightness":
        gray = (np.maximum.reduce([r, g, b]) + np.minimum.reduce([r, g, b])) / 2.0
    elif mode == "max":
        gray = np.maximum.reduce([r, g, b])
    elif mode == "min":
        gray = np.minimum.reduce([r, g, b])
    else:
        gray = (r + g + b) / 3.0

    gray = np.clip(gray, 0, 255)

    if invert:
        gray = 255 - gray

    return Image.fromarray(gray.astype(np.uint8), mode="L")
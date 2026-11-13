"""S06: ручное уточнение RGBA-маски и композитинг на выбранный фон."""

import cv2
import numpy as np
from PIL import Image


BACKGROUNDS = {"white": (255, 255, 255), "black": (0, 0, 0), "gray": (128, 128, 128)}


def refine_alpha(image: Image.Image, *, operation="erode", radius=1, feather=0.0) -> Image.Image:
    rgba = np.array(image.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[..., 3]
    if operation != "none" and radius:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        operation_code = cv2.MORPH_ERODE if operation == "erode" else cv2.MORPH_DILATE
        alpha = cv2.erode(alpha, kernel) if operation_code == cv2.MORPH_ERODE else cv2.dilate(alpha, kernel)
    if feather > 0:
        alpha = cv2.GaussianBlur(alpha, (0, 0), feather)
    rgba[..., 3] = alpha
    return Image.fromarray(rgba, "RGBA")


def alpha_composite(image: Image.Image, *, background="white") -> Image.Image:
    rgba = image.convert("RGBA")
    base = Image.new("RGBA", rgba.size, BACKGROUNDS[background] + (255,))
    return Image.alpha_composite(base, rgba).convert("RGB")

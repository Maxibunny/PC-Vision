"""Legacy Gaussian blur, retained for backward compatibility.

Uses Pillow on opaque colour channels and preserves alpha separately.
"""
from PIL import Image, ImageFilter


def apply(pil_image: Image.Image, radius: float = 2.0) -> Image.Image:
    if radius == 0:
        return pil_image.copy()
    alpha = pil_image.getchannel("A") if "A" in pil_image.getbands() else None
    data = pil_image.convert("L" if pil_image.mode in ("L", "LA") else "RGB")
    output = data.filter(ImageFilter.GaussianBlur(radius=radius))
    if alpha is None:
        return output
    if output.mode == "L":
        return Image.merge("LA", (output, alpha))
    return Image.merge("RGBA", (*output.split(), alpha))

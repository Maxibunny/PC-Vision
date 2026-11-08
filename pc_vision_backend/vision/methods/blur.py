from PIL import Image, ImageFilter


def apply(pil_image: Image.Image, radius: float = 2.0) -> Image.Image:
    """
    Gaussian blur.

    :param pil_image: input PIL image
    :param radius: blur radius
    :return: processed PIL image
    """
    image = pil_image.convert("RGB")
    return image.filter(ImageFilter.GaussianBlur(radius=radius))
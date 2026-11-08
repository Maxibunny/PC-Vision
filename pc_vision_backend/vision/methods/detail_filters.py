"""S04 detail filters using OpenCV 4.x (8-bit display-referred images).

All filters preserve input dimensions and, for RGBA, the original alpha channel.
Filtering is on 8-bit sRGB-coded channels, not scene-linear RAW data. Results
are bounded to [0, 255] by OpenCV/Pillow; algorithms do not invent detail.

References for definitions: OpenCV imgproc GaussianBlur, medianBlur,
bilateralFilter; OpenCV photo fastNlMeansDenoising(Colored); Pillow UnsharpMask.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageFilter


def _split(image: Image.Image):
    alpha = image.getchannel("A") if "A" in image.getbands() else None
    if image.mode in ("L", "LA"):
        data = np.ascontiguousarray(np.asarray(image.getchannel("L"), dtype=np.uint8))
    else:
        data = np.ascontiguousarray(np.asarray(image.convert("RGB"), dtype=np.uint8))
    return data, alpha


def _join(data: np.ndarray, alpha: Image.Image | None) -> Image.Image:
    result = Image.fromarray(np.ascontiguousarray(data, dtype=np.uint8))
    if alpha is not None:
        if result.mode == "L":
            return Image.merge("LA", (result, alpha))
        return Image.merge("RGBA", (*result.split(), alpha))
    return result


def _blend(image: Image.Image, filtered: np.ndarray, strength: float) -> Image.Image:
    if strength <= 0:
        return image.copy()
    data, alpha = _split(image)
    if strength < 1:
        filtered = cv2.addWeighted(data, 1 - strength, filtered, strength, 0.0)
    return _join(filtered, alpha)


def gaussian_filter(image: Image.Image, kernel_size: int = 7,
                    sigma: float = 1.5, strength: float = 1.0) -> Image.Image:
    """Spatial Gaussian convolution, reflecting around edges to avoid dark borders.

    Kernel size is explicit and odd; effective radius is (kernel_size-1)/2.
    Higher sigma softens edges and also removes high-frequency details.
    """
    if strength == 0:
        return image.copy()
    pixels, _ = _split(image)
    filtered = cv2.GaussianBlur(pixels, (kernel_size, kernel_size), sigmaX=sigma,
                                sigmaY=sigma, borderType=cv2.BORDER_REFLECT_101)
    return _blend(image, filtered, strength)


def median_filter(image: Image.Image, kernel_size: int = 3,
                  strength: float = 1.0) -> Image.Image:
    """Nonlinear rank filter: useful for isolated hot/dead pixels (impulse noise).

    RGB channels are filtered independently. Not a general Gaussian denoiser.
    """
    if strength == 0:
        return image.copy()
    pixels, _ = _split(image)
    filtered = cv2.medianBlur(pixels, kernel_size)
    return _blend(image, filtered, strength)


def bilateral_filter(image: Image.Image, diameter: int = 7,
                     sigma_color: float = 45.0, sigma_space: float = 4.0,
                     strength: float = 1.0) -> Image.Image:
    """Range-and-spatial weighted bilateral smoothing (OpenCV).

    sigma_color is intensity units (0..255), not a percentage. Edges survive
    better than a Gaussian with the same neighborhood, at greater runtime cost.
    """
    if strength == 0:
        return image.copy()
    pixels, _ = _split(image)
    filtered = cv2.bilateralFilter(pixels, d=diameter,
                                   sigmaColor=sigma_color, sigmaSpace=sigma_space,
                                   borderType=cv2.BORDER_REFLECT_101)
    return _blend(image, filtered, strength)


def unsharp_mask(image: Image.Image, radius: float = 1.5,
                 amount_percent: int = 125, threshold: int = 3) -> Image.Image:
    """Unsharp mask: original + amount*(original - Gaussian(original)).

    Threshold suppresses enhancement of weak differences; high amounts may
    produce halos and reveal noise. Does not recover out-of-focus information.
    """
    if amount_percent == 0:
        return image.copy()
    data, alpha = _split(image)
    rgb_or_gray = Image.fromarray(data)
    out = rgb_or_gray.filter(ImageFilter.UnsharpMask(
        radius=radius, percent=amount_percent, threshold=threshold))
    return _join(np.asarray(out), alpha)


def nlm_denoise(image: Image.Image, h_luma: float = 7.0,
                h_color: float = 7.0, strength: float = 1.0) -> Image.Image:
    """Patch-similarity non-local means, with fixed 7x7 template and 21x21 search.

    Image must be <= 2 Mpix to bound CPU work for a synchronous REST endpoint.
    Strong h suppresses detail alongside noise; mostly useful for fine grain.
    """
    if strength == 0:
        return image.copy()
    if image.width * image.height > 2_000_000:
        raise ValueError("NLM ограничен 2 млн пикселей из-за высокой стоимости вычислений; уменьшите изображение")
    data, _ = _split(image)
    # NLM colour-space conversion can perturb an exactly constant frame.
    # Avoid quantisation drift when the image contains no noise to remove.
    if np.array_equal(np.max(data, axis=(0, 1)), np.min(data, axis=(0, 1))):
        return image.copy()
    if data.ndim == 2:
        processed = cv2.fastNlMeansDenoising(data, None, h=h_luma,
                                             templateWindowSize=7, searchWindowSize=21)
    else:
        # OpenCV's coloured NLM explicitly expects BGR, not PIL's RGB order.
        bgr = cv2.cvtColor(data, cv2.COLOR_RGB2BGR)
        filtered = cv2.fastNlMeansDenoisingColored(bgr, None, h=h_luma, hColor=h_color,
                                                   templateWindowSize=7, searchWindowSize=21)
        processed = cv2.cvtColor(filtered, cv2.COLOR_BGR2RGB)
    return _blend(image, processed, strength)


def box_blur(image: Image.Image, kernel_size: int = 5,
             strength: float = 1.0) -> Image.Image:
    """Normalized uniform box blur for fast baseline smoothing (not edge-preserving)."""
    if strength == 0:
        return image.copy()
    data, _ = _split(image)
    filtered = cv2.blur(data, (kernel_size, kernel_size), borderType=cv2.BORDER_REFLECT_101)
    return _blend(image, filtered, strength)


def high_boost_sharpen(image: Image.Image, radius: float = 1.0,
                       amount: float = 0.8, threshold: int = 3) -> Image.Image:
    """Thresholded Gaussian high-boost on 8-bit RGB; gain is dimensionless."""
    if amount <= 0:
        return image.copy()
    data, alpha = _split(image)
    blurred = cv2.GaussianBlur(data, (0, 0), sigmaX=radius, sigmaY=radius,
                               borderType=cv2.BORDER_REFLECT_101)
    delta = data.astype(np.float32) - blurred.astype(np.float32)
    if threshold > 0:
        delta[np.abs(delta) < threshold] = 0
    filtered = np.clip(data.astype(np.float32) + amount * delta, 0, 255).round().astype(np.uint8)
    return _join(filtered, alpha)

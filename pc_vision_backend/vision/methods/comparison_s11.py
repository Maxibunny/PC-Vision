"""S11: exact-pixel reference comparison, without geometric registration.

Both inputs are composited onto white for defined comparisons of RGBA images.
Metrics are not a measure of perceived enhancement without a valid reference.
"""
from __future__ import annotations

import math
import cv2
import numpy as np
from PIL import Image


class ComparisonNotPossible(ValueError):
    """Input images need matching pixel geometry or explicit registration."""


def _rgb_opaque(image: Image.Image) -> np.ndarray:
    if "A" in image.getbands():
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return np.asarray(Image.alpha_composite(background, rgba).convert("RGB"), dtype=np.uint8)
    return np.asarray(image.convert("RGB"), dtype=np.uint8)


def _prepare(image: Image.Image, secondary_image: Image.Image):
    if image.size != secondary_image.size:
        raise ComparisonNotPossible(
            "Сравнение по пикселям требует одинаковый размер A и B. "
            "Сначала выровняйте изображения или измените размер без искажения пропорций."
        )
    a = _rgb_opaque(image)
    b = _rgb_opaque(secondary_image)
    return a, b


def compare_statistics(image: Image.Image, secondary_image: Image.Image) -> dict:
    """Compute channel-wise MSE, MAE, PSNR and local 11×11 Gaussian SSIM."""
    a, b = _prepare(image, secondary_image)
    fa = a.astype(np.float32)
    fb = b.astype(np.float32)
    delta = fa - fb
    mse = float(np.mean(delta ** 2, dtype=np.float64))
    mae = float(np.mean(np.abs(delta), dtype=np.float64))
    psnr = None if mse == 0 else 10 * math.log10(255.0 * 255.0 / mse)
    # Avoid floating-point covariance cancellation for identical input.
    if mse == 0:
        return {"width": image.width, "height": image.height, "mse": 0.0,
                "mae": 0.0, "psnr_db": None, "ssim": 1.0, "identical": True,
                "compared_pixels": int(image.width * image.height),
                "note": "Пиксельные метрики после композиции прозрачности на белом фоне; не оценка художественного качества."}
    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    kernel = (11, 11)
    blur = lambda x: cv2.GaussianBlur(x, kernel, 1.5, borderType=cv2.BORDER_REFLECT_101)
    mu_a, mu_b = blur(fa), blur(fb)
    var_a = np.maximum(blur(fa * fa) - mu_a ** 2, 0)
    var_b = np.maximum(blur(fb * fb) - mu_b ** 2, 0)
    covariance = blur(fa * fb) - mu_a * mu_b
    numerator = (2 * mu_a * mu_b + c1) * (2 * covariance + c2)
    denominator = (mu_a * mu_a + mu_b * mu_b + c1) * (var_a + var_b + c2)
    ssim = float(np.mean(numerator / np.maximum(denominator, 1e-12), dtype=np.float64))
    ssim = max(-1.0, min(1.0, ssim))
    return {
        "width": image.width, "height": image.height,
        "mse": round(mse, 6), "mae": round(mae, 6),
        "psnr_db": None if psnr is None else round(psnr, 4),
        "ssim": round(ssim, 6), "identical": bool(mse == 0),
        "compared_pixels": int(image.width * image.height),
        "note": "Пиксельные метрики после композиции прозрачности на белом фоне; не оценка художественного качества."
    }


def compare_quality(image: Image.Image, *, secondary_image: Image.Image):
    stats = compare_statistics(image, secondary_image)
    output = image.copy()
    output.info["pcvision_comparison"] = stats
    return output


def difference_heatmap(image: Image.Image, *, secondary_image: Image.Image,
                       threshold: int = 0, intensity: float = 1.0,
                       view: str = "heatmap"):
    a, b = _prepare(image, secondary_image)
    delta = np.abs(a.astype(np.float32) - b.astype(np.float32))
    gray = np.mean(delta, axis=2)
    gray[gray < threshold] = 0
    magnified = np.clip(gray * intensity, 0, 255).astype(np.uint8)
    if view == "gray":
        color = np.repeat(magnified[..., None], 3, axis=2)
    else:
        color = cv2.cvtColor(cv2.applyColorMap(magnified, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
        # No color where the pixel difference is 0; false heat there is misleading.
        color[magnified == 0] = 0
    if view == "overlay":
        color = np.clip(0.45 * a.astype(np.float32) + 0.55 * color, 0, 255).astype(np.uint8)
    result = Image.fromarray(color, "RGB")
    result.info["pcvision_comparison"] = compare_statistics(image, secondary_image)
    return result

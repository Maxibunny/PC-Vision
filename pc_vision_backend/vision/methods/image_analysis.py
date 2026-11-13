"""S07: воспроизводимые, *не калиброванные* пиксельные метрики и гистограммы.

Гистограммы строятся по 64 корзинам шириной 4 уровня, координаты 0..255.
Все числа относятся к sRGB-кодированным значениям, а не к RAW/освещённости.
"""

import cv2
import numpy as np
from PIL import Image


BINS = 64


def apply(image: Image.Image) -> Image.Image:
    """Метод-анализатор не изменяет ни пиксели, ни режим изображения."""
    return image.copy()


def analyze(image: Image.Image) -> dict:
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    rgb = rgba[..., :3]
    valid = rgba[..., 3] >= 128
    if not valid.any():
        raise ValueError("Нет непрозрачных пикселей для расчёта статистики")

    pixels = rgb[valid]
    gray_full = np.rint(
        rgb[..., 0].astype(np.float32) * 0.2126
        + rgb[..., 1].astype(np.float32) * 0.7152
        + rgb[..., 2].astype(np.float32) * 0.0722
    ).clip(0, 255).astype(np.uint8)
    gray = gray_full[valid]

    hist = {}
    for name, values in zip(("red", "green", "blue"), (pixels[:, 0], pixels[:, 1], pixels[:, 2])):
        hist[name] = np.bincount(values // 4, minlength=BINS).astype(int).tolist()
    hist["gray"] = np.bincount(gray // 4, minlength=BINS).astype(int).tolist()

    # Вариация лапласиана — только эвристика локальных границ, не оценка фокуса.
    laplacian = cv2.Laplacian(gray_full, cv2.CV_32F, ksize=3)
    mask = valid.astype(np.uint8)
    valid_neighborhood = cv2.erode(mask, np.ones((3, 3), np.uint8)) > 0
    sample = laplacian[valid_neighborhood] if valid_neighborhood.any() else laplacian[valid]
    sharpness = float(np.var(sample, dtype=np.float64))

    residual = gray_full.astype(np.float32) - cv2.medianBlur(gray_full, 3).astype(np.float32)
    residual_values = residual[valid_neighborhood] if valid_neighborhood.any() else residual[valid]
    center = float(np.median(residual_values))
    noise_proxy = 1.4826 * float(np.median(np.abs(residual_values - center)))

    # 8 уровней/канал, 512 ячеек: воспроизводимая доминирующая палитра.
    indices = ((pixels[:, 0] // 32).astype(np.int32) * 64
               + (pixels[:, 1] // 32).astype(np.int32) * 8
               + (pixels[:, 2] // 32).astype(np.int32))
    color_counts = np.bincount(indices, minlength=512)
    top = np.argsort(-color_counts, kind="stable")[:5]
    dominant = [
        {"hex": f"#{int(i // 64 * 32 + 16):02X}{int(i // 8 % 8 * 32 + 16):02X}{int(i % 8 * 32 + 16):02X}",
         "percent": round(float(color_counts[i]) * 100 / len(gray), 2)}
        for i in top if color_counts[i] > 0
    ]

    return {
        "width": image.width, "height": image.height,
        "sampled_pixels": int(len(gray)),
        "brightness_mean": round(float(np.mean(gray, dtype=np.float64)), 3),
        "contrast_std": round(float(np.std(gray, dtype=np.float64)), 3),
        "sharpness_laplacian_variance": round(sharpness, 3),
        "noise_mad_proxy": round(noise_proxy, 3),
        "clipped_black_pct": round(float(np.count_nonzero(gray == 0)) * 100 / len(gray), 3),
        "clipped_white_pct": round(float(np.count_nonzero(gray == 255)) * 100 / len(gray), 3),
        "histogram_bin_width": 4,
        "histograms": hist,
        "dominant_colors": dominant,
    }

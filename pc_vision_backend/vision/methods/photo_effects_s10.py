"""S10: transparent photographic pipelines, artistic effects and scientific visualizations.

Conventions: 8-bit display-referred RGB; original alpha is preserved unchanged.
Pseudo-colour maps encode *image intensity*, not measured temperature or tissue state.
No operation reconstructs lost highlights/details, performs diagnosis, or learns from data.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

MAX_WORK_PIXELS = 4_000_000


def _source(image: Image.Image) -> tuple[np.ndarray, Image.Image | None]:
    alpha = image.getchannel('A').copy() if 'A' in image.getbands() else None
    return np.array(image.convert('RGB'), dtype=np.uint8, copy=True), alpha


def _result(rgb: np.ndarray, alpha: Image.Image | None, *, steps: list | None = None) -> Image.Image:
    result = Image.fromarray(np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8)), 'RGB')
    if alpha is not None:
        result.putalpha(alpha)
    if steps is not None:
        result.info['pcvision_pipeline_steps'] = steps
    return result


def _limit(image: Image.Image, method: str):
    if image.width * image.height > MAX_WORK_PIXELS:
        raise ValueError(f'{method}: ограничение — 4 млн пикселей. Уменьшите изображение.')


def _weighted(a: np.ndarray, b: np.ndarray, strength: float) -> np.ndarray:
    if strength <= 0:
        return a.copy()
    return cv2.addWeighted(a, 1.0 - float(strength), b, float(strength), 0)


def _lift_shadows(rgb: np.ndarray, strength: float, pivot: float = 0.53) -> np.ndarray:
    if strength <= 0:
        return rgb.copy()
    # Multiplicative luminance correction, preserves hue better than per-channel additive lift.
    y = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    weight = np.square(np.clip((pivot - y) / max(pivot, 1e-5), 0, 1))
    out = rgb.astype(np.float32) / 255.0
    out = out + (1.0 - out) * weight[..., None] * float(strength) * 0.45
    return np.uint8(np.rint(np.clip(out * 255.0, 0, 255)))


def _compress_highlights(rgb: np.ndarray, strength: float, pivot: float = 0.65) -> np.ndarray:
    if strength <= 0:
        return rgb.copy()
    y = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    weight = np.square(np.clip((y - pivot) / (1 - pivot), 0, 1))
    out = rgb.astype(np.float32) / 255.0
    # Compress display highlights, not recover saturated scene data.
    out = out * (1.0 - weight[..., None] * float(strength) * 0.35)
    return np.uint8(np.rint(np.clip(out * 255.0, 0, 255)))


def _clahe(rgb: np.ndarray, clip_limit: float, strength: float) -> np.ndarray:
    if strength == 0:
        return rgb.copy()
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=float(clip_limit), tileGridSize=(8, 8)).apply(l)
    enhanced = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2RGB)
    return _weighted(rgb, enhanced, strength)


def _clarity(rgb: np.ndarray, strength: float, radius: float) -> np.ndarray:
    if strength <= 0:
        return rgb.copy()
    # Mid-frequency local contrast: unsharp mask with larger spatial scale.
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    smoothed = cv2.GaussianBlur(l, (0, 0), sigmaX=float(radius))
    difference = l.astype(np.float32) - smoothed.astype(np.float32)
    l2 = np.uint8(np.rint(np.clip(l.astype(np.float32) + difference * float(strength), 0, 255)))
    return cv2.cvtColor(cv2.merge((l2, a, b)), cv2.COLOR_LAB2RGB)


def _saturation(rgb: np.ndarray, strength: float) -> np.ndarray:
    if strength == 0:
        return rgb.copy()
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    s = hsv[:, :, 1].astype(np.float32)
    # Adjust unsaturated pixels more gently; already saturated colors have less headroom.
    if strength > 0:
        s += (255 - s) * (s / 255.0) * (1.0 - s / 255.0) * float(strength) * 1.7
    else:
        s *= (1.0 + float(strength))
    hsv[:, :, 1] = np.uint8(np.rint(np.clip(s, 0, 255)))
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


def _sharpen(rgb: np.ndarray, amount: float) -> np.ndarray:
    if amount <= 0:
        return rgb.copy()
    blur = cv2.GaussianBlur(rgb, (0, 0), sigmaX=1.1)
    return cv2.addWeighted(rgb, 1.0 + float(amount), blur, -float(amount), 0)


def _step(name: str, algorithm: str, **params) -> dict:
    return {'name_ru': name, 'algorithm': algorithm, 'parameters': params}


def auto_photo_fix(image: Image.Image, strength: float = 0.65, noise_suppression: float = 0.25,
                   color_balance: float = 0.35, sharpening: float = 0.35) -> Image.Image:
    """Explicit moderate pipeline; no learned image-quality assessment or RAW recovery."""
    _limit(image, 'Автоулучшение')
    rgb, alpha = _source(image)
    steps = []
    if strength > 0:
        rgb = _lift_shadows(rgb, strength * 0.75)
        steps.append(_step('Смягчение теней', 'luminance_shadow_lift', strength=round(strength * .75, 3)))
        rgb = _compress_highlights(rgb, strength * 0.3)
        steps.append(_step('Сжатие ярких тонов', 'luminance_highlight_compression', strength=round(strength * .3, 3)))
        rgb = _clahe(rgb, 2.0, strength * .5)
        steps.append(_step('Локальный контраст', 'LAB_CLAHE', strength=round(strength * .5, 3), clip_limit=2.0))
    if noise_suppression > 0:
        filtered = cv2.bilateralFilter(rgb, d=5, sigmaColor=32, sigmaSpace=3)
        rgb = _weighted(rgb, filtered, noise_suppression)
        steps.append(_step('Умеренное подавление шума', 'bilateral_filter', strength=noise_suppression, diameter=5))
    if color_balance > 0:
        rgb = _saturation(rgb, color_balance)
        steps.append(_step('Коррекция насыщенности', 'HSV_saturation', strength=color_balance))
    if sharpening > 0:
        rgb = _sharpen(rgb, sharpening * 0.8)
        steps.append(_step('Небольшое усиление резкости', 'Gaussian_unsharp', amount=round(sharpening * .8, 3)))
    return _result(rgb, alpha, steps=steps)


def night_photo_fix(image: Image.Image, strength: float = 0.65, noise_suppression: float = 0.65,
                    sharpening: float = 0.2) -> Image.Image:
    _limit(image, 'Ночная фотография')
    rgb, alpha = _source(image)
    steps = []
    if noise_suppression > 0:
        # Smooth first; otherwise lifting dark tones makes low-light noise stronger.
        smooth = cv2.bilateralFilter(rgb, d=7, sigmaColor=48, sigmaSpace=5)
        rgb = _weighted(rgb, smooth, noise_suppression)
        steps.append(_step('Подавление цветового шума', 'bilateral_filter', strength=noise_suppression))
    if strength > 0:
        rgb = _lift_shadows(rgb, strength, pivot=0.7)
        steps.append(_step('Осветление теней', 'luminance_shadow_lift', strength=strength, pivot=0.7))
        rgb = _clahe(rgb, 1.8, strength * 0.45)
        steps.append(_step('Контраст в тенях', 'LAB_CLAHE', strength=round(strength * .45, 3)))
    if sharpening > 0:
        rgb = _sharpen(rgb, sharpening * .6)
        steps.append(_step('Умеренная резкость', 'Gaussian_unsharp', amount=round(sharpening * .6, 3)))
    return _result(rgb, alpha, steps=steps)


def landscape_photo_fix(image: Image.Image, strength: float = 0.65, clarity: float = 0.5,
                        saturation: float = 0.35) -> Image.Image:
    _limit(image, 'Пейзаж')
    rgb, alpha = _source(image)
    steps = []
    if strength > 0:
        rgb = _compress_highlights(rgb, strength * .5)
        steps.append(_step('Сжатие ярких тонов неба', 'luminance_highlight_compression', strength=round(strength * .5, 3)))
        rgb = _clahe(rgb, 2.0, strength * .45)
        steps.append(_step('Контраст пейзажа', 'LAB_CLAHE', strength=round(strength * .45, 3)))
    if clarity > 0:
        rgb = _clarity(rgb, clarity, 3.0)
        steps.append(_step('Локальная чёткость', 'L_channel_unsharp', strength=clarity, radius=3))
    if saturation > 0:
        rgb = _saturation(rgb, saturation)
        steps.append(_step('Цветовая насыщенность', 'HSV_saturation', strength=saturation))
    return _result(rgb, alpha, steps=steps)


def shadow_recovery(image: Image.Image, strength: float = 0.5, pivot: float = 0.55) -> Image.Image:
    rgb, alpha = _source(image)
    return _result(_lift_shadows(rgb, strength, pivot), alpha)


def highlight_recovery(image: Image.Image, strength: float = 0.5, pivot: float = 0.65) -> Image.Image:
    rgb, alpha = _source(image)
    return _result(_compress_highlights(rgb, strength, pivot), alpha)


def clarity_filter(image: Image.Image, strength: float = 0.4, radius: float = 3.0) -> Image.Image:
    rgb, alpha = _source(image)
    return _result(_clarity(rgb, strength, radius), alpha)


def sepia(image: Image.Image, strength: float = 0.85) -> Image.Image:
    rgb, alpha = _source(image)
    matrix = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168],
                       [0.272, 0.534, 0.131]], np.float32)
    target = np.clip(rgb.astype(np.float32) @ matrix.T, 0, 255).astype(np.uint8)
    return _result(_weighted(rgb, target, strength), alpha)


def posterize_effect(image: Image.Image, levels: int = 5, strength: float = 1.0) -> Image.Image:
    rgb, alpha = _source(image)
    q = np.rint(np.rint(rgb.astype(np.float32) / 255.0 * (levels - 1)) / (levels - 1) * 255).astype(np.uint8)
    return _result(_weighted(rgb, q, strength), alpha)


def pencil_sketch(image: Image.Image, blur_sigma: float = 7.0, strength: float = 1.0) -> Image.Image:
    _limit(image, 'Карандашный рисунок')
    rgb, alpha = _source(image)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    inverse = 255 - gray
    blurred = cv2.GaussianBlur(inverse, (0, 0), sigmaX=blur_sigma)
    denom = np.maximum(1, 255 - blurred).astype(np.float32)
    sketch = np.uint8(np.clip(gray.astype(np.float32) * 255.0 / denom, 0, 255))
    out = np.repeat(sketch[:, :, None], 3, axis=2)
    return _result(_weighted(rgb, out, strength), alpha)


def cartoon_effect(image: Image.Image, levels: int = 6, edge_threshold: int = 75,
                   strength: float = 1.0) -> Image.Image:
    _limit(image, 'Мультяшный эффект')
    rgb, alpha = _source(image)
    denoised = cv2.bilateralFilter(rgb, d=7, sigmaColor=60, sigmaSpace=5)
    palette = np.rint(np.rint(denoised.astype(np.float32) / 255 * (levels - 1)) /
                       (levels - 1) * 255).astype(np.uint8)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, max(1, edge_threshold // 2), edge_threshold)
    palette[edges > 0] = (15, 15, 15)
    return _result(_weighted(rgb, palette, strength), alpha)


def vignette_effect(image: Image.Image, strength: float = 0.55, radius: float = 0.8) -> Image.Image:
    rgb, alpha = _source(image)
    if strength <= 0:
        return image.copy()
    h, w = rgb.shape[:2]
    ys = (np.arange(h, dtype=np.float32) - (h - 1) / 2) / max(h / 2, 1)
    xs = (np.arange(w, dtype=np.float32) - (w - 1) / 2) / max(w / 2, 1)
    distance = np.sqrt(ys[:, None] ** 2 + xs[None, :] ** 2)
    dim = strength * np.clip((distance - radius) / max(1.4142 - radius, .001), 0, 1) ** 1.3
    return _result(rgb.astype(np.float32) * (1.0 - dim[..., None]), alpha)

PALETTES = {'viridis': cv2.COLORMAP_VIRIDIS, 'plasma': cv2.COLORMAP_PLASMA,
            'inferno': cv2.COLORMAP_INFERNO, 'magma': cv2.COLORMAP_MAGMA,
            'jet': cv2.COLORMAP_JET, 'hot': cv2.COLORMAP_HOT, 'turbo': cv2.COLORMAP_TURBO}


def apply_colormap(image: Image.Image, palette: str = 'viridis', low: int = 0,
                   high: int = 255, invert: bool = False, strength: float = 1.0) -> Image.Image:
    rgb, alpha = _source(image)
    if strength <= 0:
        return image.copy()
    if low >= high:
        raise ValueError('Границы диапазона должны удовлетворять low < high')
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    normalized = (gray.astype(np.float32) - low) * 255.0 / (high - low)
    scaled = np.uint8(np.rint(np.clip(normalized, 0, 255)))
    if invert:
        scaled = 255 - scaled
    bgr = cv2.applyColorMap(scaled, PALETTES[palette])
    colored = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return _result(_weighted(rgb, colored, strength), alpha)


def microscope_contrast(image: Image.Image, strength: float = 0.7,
                        clip_limit: float = 2.0, denoise: float = 0.25) -> Image.Image:
    _limit(image, 'Микроскопический контраст')
    rgb, alpha = _source(image)
    steps = []
    if denoise > 0:
        rgb = _weighted(rgb, cv2.medianBlur(rgb, 3), denoise)
        steps.append(_step('Медианное сглаживание', 'medianBlur', strength=denoise, kernel=3))
    if strength > 0:
        rgb = _clahe(rgb, clip_limit, strength)
        steps.append(_step('Локальный контраст', 'LAB_CLAHE', strength=strength, clip_limit=clip_limit))
    return _result(rgb, alpha, steps=steps)


def particle_analysis(image: Image.Image, threshold: int = 127, invert: bool = False,
                      min_area: int = 25, max_objects: int = 100) -> Image.Image:
    """2D binary connected components, pixel-scale properties only. Not cell diagnosis."""
    _limit(image, 'Анализ частиц')
    rgb, alpha = _source(image)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    mask = (gray < threshold if invert else gray > threshold).astype(np.uint8)
    if alpha is not None:
        mask[np.asarray(alpha) == 0] = 0
    num, labels, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
    ids = [i for i in range(1, num) if int(stats[i, cv2.CC_STAT_AREA]) >= min_area]
    ids.sort(key=lambda i: (-int(stats[i, cv2.CC_STAT_AREA]), int(stats[i, cv2.CC_STAT_TOP])))
    output = rgb.copy()
    for i in ids[:max_objects]:
        x, y, w, h, area = (int(v) for v in stats[i])
        cv2.rectangle(output, (x, y), (x + w - 1, y + h - 1), (255, 190, 15), 1)
        cx, cy = np.rint(centers[i]).astype(int)
        cv2.circle(output, (int(cx), int(cy)), 2, (255, 40, 40), -1)
    result = _result(output, alpha)
    result.info['pcvision_feature_metrics'] = {
        'kind': 'Частицы по бинарному порогу', 'count': len(ids),
        'drawn_count': min(len(ids), max_objects), 'units': 'px',
        'details': [
            {'label': 'Суммарная площадь, px²', 'value': str(sum(int(stats[i, cv2.CC_STAT_AREA]) for i in ids))},
            {'label': 'Крупнейшая частица, px²', 'value': str(int(stats[ids[0], cv2.CC_STAT_AREA]) if ids else 0)},
            {'label': 'Порог яркости', 'value': str(threshold)},
        ],
    }
    return result

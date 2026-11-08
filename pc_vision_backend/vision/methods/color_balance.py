"""S03 color adjustments for task-specific editing of sRGB photographs.

All transformations use 8-bit sRGB input and work in linear light when
changing gains/white points. This module does NOT infer a camera illuminant
from the whole image; automatic WB applies only when a neutral-like area is
present. Alpha is preserved and the original PIL image is never modified.

Color science:
- IEC sRGB transfer function and sRGB(D65) <-> CIE XYZ matrices.
- CIE 15:2004 daylight chromaticity approximation for 4,000–25,000 K.
- ICC.1:2022 annex E.3: linear Bradford chromatic adaptation.
"""
from __future__ import annotations

import re

import numpy as np
from PIL import Image

from .tone_color import _channels, _decode_srgb, _encode_srgb, _finish, _LUMA

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_D65_XY = (0.3127, 0.3290)
_D65_TEMP = 6504.0
_BRADFORD = np.array([
    [0.8951, 0.2664, -0.1614],
    [-0.7502, 1.7135, 0.0367],
    [0.0389, -0.0685, 1.0296],
], dtype=np.float64)
_RGB_TO_XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
], dtype=np.float64)
_XYZ_TO_RGB = np.linalg.inv(_RGB_TO_XYZ)


def _rgb_linear(image: Image.Image):
    data, alpha = _channels(image)
    if data.ndim == 2:
        # A grayscale image contains no reliable chromaticity information.
        return None, data, alpha
    return _decode_srgb(data.astype(np.float32)), data, alpha


def _complete(linear: np.ndarray, original: np.ndarray, alpha: np.ndarray | None,
              strength: float = 1.0) -> Image.Image:
    if strength == 0:
        return _finish(original, alpha)
    result = np.clip(linear, 0, 1)
    return _finish(_encode_srgb(result), alpha)


def _linear_gains(image: Image.Image, gains: tuple[float, float, float], strength: float = 1.0) -> Image.Image:
    linear, data, alpha = _rgb_linear(image)
    if linear is None or strength == 0 or all(abs(g - 1) < 1e-8 for g in gains):
        return image.copy()
    factors = 1 + strength * (np.asarray(gains, dtype=np.float32) - 1)
    # Use float32 arrays; no 3-channel float64 image buffers are allocated.
    return _complete(linear * factors, data, alpha)


def _neutral_sample_gains(sample: np.ndarray, max_gain: float) -> tuple[float, float, float]:
    linear = _decode_srgb(sample.astype(np.float32))
    if np.max(linear) < 1e-5:
        return (1.0, 1.0, 1.0)
    # Equal channel signal at the luminance of the measured neutral patch.
    target = float(np.dot(linear, _LUMA))
    gains = np.clip(target / np.maximum(linear, 1e-5), 1 / max_gain, max_gain)
    return tuple(float(x) for x in gains)


def white_balance(image: Image.Image, neutral_hex: str = "#808080",
                  strength: float = 1.0, max_gain: float = 3.0) -> Image.Image:
    """Make a user-chosen *neutral* patch achromatic using linear RGB gains.

    Neutral swatch must represent white/gray, not a saturated material.
    Non-neutral reference patches cause unwanted color cast; for them use
    manual RGB controls. The patch may be picked with Android eyedropper.
    """
    if not _HEX.fullmatch(neutral_hex):
        raise ValueError("neutral_hex должен быть записан как #RRGGBB")
    sample = np.array([int(neutral_hex[i:i+2], 16) for i in (1, 3, 5)], dtype=np.uint8)
    return _linear_gains(image, _neutral_sample_gains(sample, max_gain), strength)


def auto_white_balance(image: Image.Image, strength: float = 0.8,
                       max_gain: float = 2.5, neutral_chroma: float = 0.30,
                       min_luma: int = 20, max_luma: int = 235) -> Image.Image:
    """Neutral-pixel median WB, rejecting shadow, highlights and vivid colors.

    A frame without suitable low-chroma regions is returned unchanged rather
    than forcing a potentially incorrect 'white balance'. Neutral detection
    does not guarantee true white; users should verify reference content.
    """
    data, _ = _channels(image)
    if data.ndim != 3 or strength == 0:
        return image.copy()
    max_rgb = np.max(data, axis=2).astype(np.float32)
    min_rgb = np.min(data, axis=2).astype(np.float32)
    luma = np.tensordot(data.astype(np.float32), _LUMA, axes=([-1], [0]))
    mask = ((max_rgb - min_rgb) <= neutral_chroma * np.maximum(max_rgb, 1.0)) & (
        luma >= min_luma) & (luma <= max_luma)
    count = int(mask.sum())
    # At least 0.2% of frame (and at least 4 pixels for tiny images).
    if count < min(data.shape[0] * data.shape[1], max(4, int(mask.size * 0.002))):
        return image.copy()
    sample = np.median(data[mask], axis=0).astype(np.float32)
    gains = _neutral_sample_gains(sample, max_gain)
    return _linear_gains(image, gains, strength)


def rgb_balance(image: Image.Image, red_gain: float = 1.0,
                green_gain: float = 1.0, blue_gain: float = 1.0,
                strength: float = 1.0) -> Image.Image:
    """Per-channel linear-light multipliers. Unity gains leave image intact."""
    return _linear_gains(image, (red_gain, green_gain, blue_gain), strength)


def _daylight_xy(kelvin: float):
    """CIE D daylight locus: 4,000 <= CCT <= 25,000 Kelvin."""
    if 4000 <= kelvin <= 7000:
        x = 0.244063 + 0.09911e3 / kelvin + 2.9678e6 / kelvin**2 - 4.6070e9 / kelvin**3
    elif 7000 < kelvin <= 25000:
        x = 0.237040 + 0.24748e3 / kelvin + 1.9018e6 / kelvin**2 - 2.0064e9 / kelvin**3
    else:
        raise ValueError("Для CIE D допустимо 4000–25000 K")
    y = -3 * x * x + 2.870 * x - 0.275
    return x, y


def _xy_to_xyz(x: float, y: float):
    return np.array((x / y, 1.0, (1.0 - x - y) / y), dtype=np.float64)


def _bradford_matrix(src_xy: tuple[float, float], dst_xy: tuple[float, float]):
    source = _BRADFORD @ _xy_to_xyz(*src_xy)
    target = _BRADFORD @ _xy_to_xyz(*dst_xy)
    transform = np.linalg.solve(_BRADFORD, np.diag(target / source) @ _BRADFORD)
    return _XYZ_TO_RGB @ transform @ _RGB_TO_XYZ


def temperature_tint(image: Image.Image, temperature_k: int = 6504,
                     tint: float = 0.0, strength: float = 1.0) -> Image.Image:
    """D65-to-CIE-D color-grade via Bradford adaptation in linear sRGB.

    This is a creative sRGB white-point shift, NOT the measured illuminant or
    CCT of the photographed scene. Tint shifts daylight xy y by +/-0.008.
    +tint trends towards green; -tint trends towards magenta.
    """
    if strength == 0 or (temperature_k == 6504 and tint == 0):
        return image.copy()
    linear, data, alpha = _rgb_linear(image)
    if linear is None:
        return image.copy()
    ref_x, ref_y = _daylight_xy(_D65_TEMP)
    dest_x, dest_y = _daylight_xy(temperature_k)
    target_xy = (_D65_XY[0] + dest_x - ref_x,
                 _D65_XY[1] + dest_y - ref_y + tint * 0.008)
    matrix = _bradford_matrix(_D65_XY, target_xy).astype(np.float32)
    altered = linear @ matrix.T
    # Blend before gamut clipping: strength 0 means mathematically unchanged.
    output = linear + strength * (altered - linear)
    return _complete(output, data, alpha)


def vibrance(image: Image.Image, amount: float = 0.0) -> Image.Image:
    """Boost muted HSV saturation more than already-saturated colors.

    Assumes display-referred RGB; NOT a calibrated perceptual saturation
    control or automatic skin-tone detector. Neutrals remain neutral.
    """
    if amount == 0:
        return image.copy()
    data, alpha = _channels(image)
    if data.ndim == 2:
        return image.copy()
    hsv = np.asarray(Image.fromarray(data, "RGB").convert("HSV"), dtype=np.uint8).copy()
    s = hsv[:, :, 1].astype(np.float32) / 255.0
    mapped = s * (1.0 + amount * (1.0 - s))
    hsv[:, :, 1] = np.clip(np.rint(mapped * 255), 0, 255).astype(np.uint8)
    return _finish(np.asarray(Image.fromarray(hsv, "HSV").convert("RGB")), alpha)

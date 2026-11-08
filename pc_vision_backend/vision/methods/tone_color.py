"""S03: reproducible 8-bit tone/colour operators (Pillow + NumPy).

Definitions: Rec.709 coefficients on *encoded* RGB represent a luma proxy,
not physical luminance. Exposure is applied in linear-light sRGB; equalisation
and CLAHE are applied to encoded luma, with chroma-preserving additive deltas.
All methods preserve alpha and never modify the input object.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

_LUMA = np.array((0.2126, 0.7152, 0.0722), dtype=np.float32)


def _channels(image: Image.Image):
    """Return working 8-bit color array and the original alpha, if any."""
    grayscale = image.mode in ("1", "L", "LA")
    has_alpha = "A" in image.getbands() or "transparency" in image.info
    alpha = np.asarray(image.convert("RGBA").getchannel("A"), dtype=np.uint8).copy() if has_alpha else None
    mode = "L" if grayscale else "RGB"
    data = np.asarray(image.convert(mode), dtype=np.uint8).copy()
    return data, alpha


def _finish(data: np.ndarray, alpha: np.ndarray | None):
    arr = np.clip(np.rint(data), 0, 255).astype(np.uint8)
    result = Image.fromarray(arr, "L" if arr.ndim == 2 else "RGB")
    if alpha is not None:
        result.putalpha(Image.fromarray(alpha, "L"))
    return result


def _luma(data):
    if data.ndim == 2:
        return data.astype(np.float32)
    return np.tensordot(data.astype(np.float32), _LUMA, axes=([-1], [0]))


def _tone(image, transform):
    data, alpha = _channels(image)
    luma = _luma(data)
    altered = transform(luma)
    if data.ndim == 2:
        return _finish(altered, alpha)
    # Add equal delta in each channel; color differences stay unchanged until
    # gamut clipping. This avoids RGB-channel histogram equalisation color casts.
    return _finish(data.astype(np.float32) + (altered - luma)[..., None], alpha)


def brightness_adjustment(image: Image.Image, brightness: int = 0) -> Image.Image:
    """Offset coded Rec.709 luma by brightness in [-100, 100] code values."""
    if brightness == 0:
        return image.copy()
    return _tone(image, lambda y: np.clip(y + brightness, 0, 255))


def contrast_adjustment(image: Image.Image, contrast: int = 0) -> Image.Image:
    """Linear contrast about midgray; -100 yields flat midgray, +100 doubles."""
    if contrast == 0:
        return image.copy()
    factor = 1 + contrast / 100.0
    return _tone(image, lambda y: np.clip(127.5 + factor * (y - 127.5), 0, 255))


def _stretch(values: np.ndarray, low: float, high: float):
    if high - low < 1.0:
        return values.copy()
    return np.clip((values - low) * (255.0 / (high - low)), 0, 255)


def auto_contrast(image: Image.Image, clip_percent: float = 0.5,
                  per_channel: bool = False) -> Image.Image:
    """Percentile stretch, default luminance-like to minimize colour shifts."""
    data, alpha = _channels(image)
    if per_channel and data.ndim == 3:
        arr = data.astype(np.float32)
        out = np.empty_like(arr)
        for channel in range(3):
            lo, hi = np.percentile(arr[:, :, channel], (clip_percent, 100 - clip_percent))
            out[:, :, channel] = _stretch(arr[:, :, channel], lo, hi)
        return _finish(out, alpha)
    luma = _luma(data)
    low, high = np.percentile(luma, (clip_percent, 100 - clip_percent))
    if high - low < 1.0:
        return image.copy()
    return _tone(image, lambda y: _stretch(y, low, high))


def _equalization_lut(values: np.ndarray):
    hist = np.bincount(values.astype(np.uint8).ravel(), minlength=256)
    occupied = np.flatnonzero(hist)
    if occupied.size < 2:
        return np.arange(256, dtype=np.float32)
    cdf = np.cumsum(hist, dtype=np.float64)
    first = cdf[occupied[0]]
    denom = values.size - first
    if denom <= 0:
        return np.arange(256, dtype=np.float32)
    return np.clip((cdf - first) * (255.0 / denom), 0, 255).astype(np.float32)


def histogram_equalization(image: Image.Image, strength: float = 1.0) -> Image.Image:
    """CDF equalisation of 8-bit encoded luma, blended with the original."""
    if strength == 0:
        return image.copy()
    return _tone(image, lambda y: y * (1 - strength) +
                 _equalization_lut(np.rint(y).astype(np.uint8))[np.rint(y).astype(np.uint8)] * strength)


def _clahe_lut(tile: np.ndarray, clip_limit: float):
    hist = np.bincount(tile.ravel(), minlength=256).astype(np.int64)
    if np.count_nonzero(hist) < 2:
        return np.arange(256, dtype=np.float32)
    max_bin = max(1, int(np.ceil(clip_limit * tile.size / 256)))
    excess = np.maximum(hist - max_bin, 0)
    hist = np.minimum(hist, max_bin)
    amount = int(excess.sum())
    hist += amount // 256
    remain = amount % 256
    if remain:
        hist[np.linspace(0, 255, remain, dtype=np.intp)] += 1
    cumulative = np.cumsum(hist, dtype=np.float64)
    # Do not remap a flat (or almost flat) tile into arbitrary full contrast.
    nonzero = np.flatnonzero(hist)
    start = cumulative[nonzero[0]]
    denom = tile.size - start
    if denom <= 0:
        return np.arange(256, dtype=np.float32)
    return np.clip((cumulative - start) * 255 / denom, 0, 255).astype(np.float32)


def _axis_neighbors(length: int, count: int, centers: np.ndarray):
    coords = np.arange(length, dtype=np.float32)
    hi = np.searchsorted(centers, coords, side="right").clip(1, count - 1)
    lo = hi - 1
    weights = ((coords - centers[lo]) / (centers[hi] - centers[lo])).clip(0, 1)
    return lo, hi, weights


def clahe(image: Image.Image, clip_limit: float = 2.0, tiles_x: int = 8,
          tiles_y: int = 8, strength: float = 1.0) -> Image.Image:
    """Clipped local histogram equalisation with bilinear LUT interpolation.

    For very small images the tile grid shrinks. clip_limit is histogram
    cap relative to the uniform per-bin count, not a global contrast multiplier.
    """
    if strength == 0:
        return image.copy()
    data, alpha = _channels(image)
    luma = _luma(data)
    vals = np.clip(np.rint(luma), 0, 255).astype(np.uint8)
    h, w = vals.shape
    nx, ny = min(w, tiles_x), min(h, tiles_y)
    xcuts = np.linspace(0, w, nx + 1, dtype=int)
    ycuts = np.linspace(0, h, ny + 1, dtype=int)
    centers_x = (xcuts[:-1] + xcuts[1:] - 1) / 2.0
    centers_y = (ycuts[:-1] + ycuts[1:] - 1) / 2.0
    tables = np.empty((ny, nx, 256), dtype=np.float32)
    for iy in range(ny):
        for ix in range(nx):
            tile = vals[ycuts[iy]:ycuts[iy + 1], xcuts[ix]:xcuts[ix + 1]]
            tables[iy, ix] = _clahe_lut(tile, clip_limit)
    if nx == 1:
        xlo = xhi = np.zeros(w, dtype=int)
        xweight = np.zeros(w, dtype=np.float32)
    else:
        xlo, xhi, xweight = _axis_neighbors(w, nx, centers_x)
    if ny == 1:
        ylo = yhi = np.zeros(h, dtype=int)
        yweight = np.zeros(h, dtype=np.float32)
    else:
        ylo, yhi, yweight = _axis_neighbors(h, ny, centers_y)

    mapped = np.empty((h, w), dtype=np.float32)
    for y in range(h):
        p = vals[y]
        a = tables[ylo[y], xlo, p]
        b = tables[ylo[y], xhi, p]
        c = tables[yhi[y], xlo, p]
        d = tables[yhi[y], xhi, p]
        top = a + (b - a) * xweight
        bottom = c + (d - c) * xweight
        mapped[y] = top + (bottom - top) * yweight[y]
    adjusted = luma * (1 - strength) + mapped * strength
    if data.ndim == 2:
        return _finish(adjusted, alpha)
    return _finish(data.astype(np.float32) + (adjusted - luma)[..., None], alpha)


def _decode_srgb(rgb):
    values = rgb / 255.0
    return np.where(values <= 0.04045, values / 12.92,
                    ((values + 0.055) / 1.055) ** 2.4)


def _encode_srgb(linear):
    values = np.clip(linear, 0, 1)
    return 255 * np.where(values <= 0.0031308, 12.92 * values,
                          1.055 * np.power(values, 1 / 2.4) - 0.055)


def exposure_correction(image: Image.Image, exposure_ev: float = 0.0) -> Image.Image:
    """Multiply LINEAR-light channels by 2**EV; highlight clipping is possible."""
    if exposure_ev == 0:
        return image.copy()
    data, alpha = _channels(image)
    output = _encode_srgb(_decode_srgb(data.astype(np.float32)) * (2.0 ** exposure_ev))
    return _finish(output, alpha)


def levels_correction(image: Image.Image, black_point: int = 0,
                      white_point: int = 255, gamma: float = 1.0,
                      output_black: int = 0, output_white: int = 255,
                      mode: str = "luminance") -> Image.Image:
    """Levels: output = out_lo + (out_hi-out_lo)*clamp((x-b)/(w-b))**(1/gamma)."""
    if (black_point, white_point, gamma, output_black, output_white) == (0, 255, 1.0, 0, 255):
        return image.copy()
    def map_levels(arr):
        normalized = np.clip((arr - black_point) / (white_point - black_point), 0, 1)
        return output_black + (output_white - output_black) * np.power(normalized, 1 / gamma)
    if mode == "channels":
        data, alpha = _channels(image)
        return _finish(map_levels(data.astype(np.float32)), alpha)
    return _tone(image, map_levels)


def hsv_adjustment(image: Image.Image, hue_shift: float = 0.0,
                   saturation_factor: float = 1.0, value_factor: float = 1.0) -> Image.Image:
    """HSV color edit in Pillow's 8-bit HSV space (hue circular)."""
    if hue_shift == 0 and saturation_factor == 1 and value_factor == 1:
        return image.copy()
    data, alpha = _channels(image)
    if data.ndim == 2:
        return _finish(data.astype(np.float32) * value_factor, alpha)
    hsv = np.asarray(Image.fromarray(data, "RGB").convert("HSV"), dtype=np.uint8).copy()
    hue = hsv[:, :, 0].astype(np.float32)
    hue = np.mod(hue + hue_shift * (256 / 360), 256)
    hsv[:, :, 0] = np.rint(hue).astype(np.uint8)
    hsv[:, :, 1] = np.clip(np.rint(hsv[:, :, 1].astype(np.float32) * saturation_factor), 0, 255).astype(np.uint8)
    hsv[:, :, 2] = np.clip(np.rint(hsv[:, :, 2].astype(np.float32) * value_factor), 0, 255).astype(np.uint8)
    result = np.asarray(Image.fromarray(hsv, "HSV").convert("RGB"), dtype=np.uint8)
    return _finish(result, alpha)


def saturation(image: Image.Image, saturation_factor: float = 1.0) -> Image.Image:
    """Convenience preset of hsv_adjustment; one shared implementation."""
    return hsv_adjustment(image, saturation_factor=saturation_factor)

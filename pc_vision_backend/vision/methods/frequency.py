"""S07: FFT-анализ/фильтры в пространстве кодированного RGB.

Нормированные частоты: f = cycles/pixel / 0.5, где 1.0 — Найквист по оси.
Для low pass используется H(f)=exp(-0.5*(f/cutoff)^2), для high pass 1-H.
Обратное FFT: NumPy 'backward' (1/(width*height) в ifft2).
"""

import numpy as np
from PIL import Image


def _rgb_alpha(image):
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    return rgba[..., :3].copy(), rgba[..., 3].copy(), "A" in image.getbands()


def _finish(rgb, alpha, has_alpha):
    out = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    if has_alpha:
        return Image.fromarray(np.dstack((out, alpha)), mode="RGBA")
    return Image.fromarray(out, mode="RGB")


def _freq_grid(h, w):
    fx = np.fft.fftfreq(w) * 2.0
    fy = np.fft.fftfreq(h) * 2.0
    return fx[None, :], fy[:, None]


def _gauss_lowpass(radius, cutoff):
    return np.exp(-0.5 * (radius / cutoff) ** 2)


def _filter(image, mask, *, display_details=False, gain=1.0):
    rgb, alpha, has_alpha = _rgb_alpha(image)
    # Постоянная alpha-маска не нужна для фильтрации обычного JPEG.
    alpha_fraction = alpha.astype(np.float32) / 255.0
    is_transparent = has_alpha and np.any(alpha != 255)
    result = np.empty_like(rgb, dtype=np.float32)
    if is_transparent:
        # Premultiplied RGBA предотвращает влияние невидимых RGB на края объекта.
        coverage = np.fft.ifft2(np.fft.fft2(alpha_fraction) * mask).real
        # При signed high-pass значения coverage близки к нулю;
        # в этом режиме показывается деталь на сером фоне без деления.
    for channel in range(3):
        original = rgb[..., channel].astype(np.float32)
        work = original * alpha_fraction if is_transparent else original
        freq = np.fft.fft2(work)
        reconstructed = np.fft.ifft2(freq * mask).real
        if display_details:
            # Signed residual: средний серый = 128 (не восстановленная фотография).
            if is_transparent:
                reconstructed = np.divide(reconstructed, np.maximum(alpha_fraction, 1 / 255),
                                          out=np.zeros_like(reconstructed), where=alpha_fraction > 0)
            result[..., channel] = 128.0 + gain * reconstructed
        elif is_transparent:
            result[..., channel] = np.divide(
                reconstructed, np.maximum(coverage, 1 / 255),
                out=np.zeros_like(reconstructed), where=coverage > (1 / 255),
            )
        else:
            result[..., channel] = reconstructed
    return _finish(result, alpha, has_alpha)


def spectrum(image: Image.Image, *, percentile=99.5, window=True) -> Image.Image:
    rgb, alpha, has_alpha = _rgb_alpha(image)
    gray = (rgb[..., 0].astype(np.float32) * 0.2126 + rgb[..., 1].astype(np.float32) * 0.7152
            + rgb[..., 2].astype(np.float32) * 0.0722)
    if has_alpha:
        gray *= alpha.astype(np.float32) / 255
    if window:
        gray = gray * np.outer(np.hanning(gray.shape[0]), np.hanning(gray.shape[1]))
    fft = np.fft.fftshift(np.fft.fft2(gray))
    power = np.log1p(np.abs(fft) / max(1, gray.size))
    power[gray.shape[0] // 2, gray.shape[1] // 2] = 0  # DC не подавляет видимость деталей
    # На синусоиде спектр разрежен (два пика), поэтому процентиль
    # вычисляем по ненулевым отсчётам. Иначе p99.5 всех 4096 ячеек = 0.
    positive = power[power > 1e-12]
    scale = float(np.percentile(positive, percentile)) if positive.size else 0.0
    if scale < 1e-12:
        return Image.new("L", image.size, 0)
    return Image.fromarray(np.rint(np.clip(power / scale * 255, 0, 255)).astype(np.uint8), "L")


def low_pass(image: Image.Image, *, cutoff_percent=12.0) -> Image.Image:
    fx, fy = _freq_grid(image.height, image.width)
    radius = np.hypot(fx, fy)
    return _filter(image, _gauss_lowpass(radius, cutoff_percent / 100))


def high_pass(image: Image.Image, *, cutoff_percent=12.0, gain=1.0) -> Image.Image:
    fx, fy = _freq_grid(image.height, image.width)
    radius = np.hypot(fx, fy)
    mask = 1.0 - _gauss_lowpass(radius, cutoff_percent / 100)
    return _filter(image, mask, display_details=True, gain=gain)


def band_pass(image: Image.Image, *, low_percent=5.0, high_percent=35.0, gain=1.0) -> Image.Image:
    fx, fy = _freq_grid(image.height, image.width)
    radius = np.hypot(fx, fy)
    mask = ((1 - _gauss_lowpass(radius, low_percent / 100))
            * _gauss_lowpass(radius, high_percent / 100))
    return _filter(image, mask, display_details=True, gain=gain)


def notch_reject(image: Image.Image, *, frequency_x=35.0, frequency_y=0.0,
                 width_percent=3.0, strength=1.0) -> Image.Image:
    fx, fy = _freq_grid(image.height, image.width)
    x, y = frequency_x / 100, frequency_y / 100
    sigma = width_percent / 100
    # Real-valued image -> complex-conjugate symmetric frequency coefficients.
    dplus = ((fx - x) ** 2 + (fy - y) ** 2) / (2 * sigma ** 2)
    dminus = ((fx + x) ** 2 + (fy + y) ** 2) / (2 * sigma ** 2)
    mask = (1.0 - strength * np.exp(-dplus)) * (1.0 - strength * np.exp(-dminus))
    return _filter(image, mask)

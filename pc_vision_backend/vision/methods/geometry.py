"""Этап S02: геометрия и дополнительные полутоновые преобразования."""
import numpy as np
from PIL import Image, ImageOps


def flip_vertical(image: Image.Image) -> Image.Image:
    return ImageOps.flip(image)


def rotate_90(image: Image.Image) -> Image.Image:
    return image.transpose(Image.Transpose.ROTATE_90)


def rotate_180(image: Image.Image) -> Image.Image:
    return image.transpose(Image.Transpose.ROTATE_180)


def rotate_270(image: Image.Image) -> Image.Image:
    return image.transpose(Image.Transpose.ROTATE_270)


def rotate_custom(image: Image.Image, angle: float = 0) -> Image.Image:
    return image.convert("RGB").rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(0, 0, 0))


def resize(image: Image.Image, width: int = 640, height: int = 480) -> Image.Image:
    return image.resize((width, height), Image.Resampling.LANCZOS)


def grayscale_luminance(image: Image.Image) -> Image.Image:
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    return Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8), "L")


def grayscale_invert(image: Image.Image) -> Image.Image:
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    gray = np.clip(255 - rgb.mean(axis=2), 0, 255).astype(np.uint8)
    return Image.fromarray(gray, "L")


# Новые методы S02 работают в координатах изображения после EXIF transpose.

def crop_percent(image: Image.Image, left: float = 0, top: float = 0,
                 right: float = 100, bottom: float = 100) -> Image.Image:
    """Кадрирует по относительным границам 0–100%, не выходя за пиксели."""
    w, h = image.size
    x0 = max(0, min(w - 1, int(np.floor(w * left / 100))))
    y0 = max(0, min(h - 1, int(np.floor(h * top / 100))))
    x1 = max(x0 + 1, min(w, int(np.ceil(w * right / 100))))
    y1 = max(y0 + 1, min(h, int(np.ceil(h * bottom / 100))))
    return image.crop((x0, y0, x1, y1))


def center_crop(image: Image.Image, aspect_ratio: float = 1.0) -> Image.Image:
    """Обрезает центр до заданного соотношения сторон width / height."""
    w, h = image.size
    if w / h > aspect_ratio:
        new_w = max(1, min(w, round(h * aspect_ratio)))
        new_h = h
    else:
        new_w = w
        new_h = max(1, min(h, round(w / aspect_ratio)))
    x0 = (w - new_w) // 2
    y0 = (h - new_h) // 2
    return image.crop((x0, y0, x0 + new_w, y0 + new_h))


def fit_to_square(image: Image.Image, size: int = 512,
                  background: str = "black") -> Image.Image:
    """Масштабирует без искажения пропорций и дополняет холст до квадрата."""
    if background not in _BACKGROUND:
        raise ValueError("Unknown fill color")
    rgb = image.convert("RGB")
    fitted = ImageOps.contain(rgb, (size, size), method=Image.Resampling.LANCZOS)
    result = Image.new("RGB", (size, size), _BACKGROUND[background])
    result.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
    return result


def pad_image(image: Image.Image, margin_percent: float = 10,
              background: str = "black") -> Image.Image:
    """Добавляет одинаковые поля в % от соответствующего измерения."""
    if background not in _BACKGROUND:
        raise ValueError("Unknown fill color")
    w, h = image.size
    margin_x, margin_y = round(w * margin_percent / 100), round(h * margin_percent / 100)
    result = Image.new("RGB", (w + margin_x * 2, h + margin_y * 2), _BACKGROUND[background])
    result.paste(image.convert("RGB"), (margin_x, margin_y))
    return result


def scale(image: Image.Image, factor: float = 1.0) -> Image.Image:
    """Меняет размеры пропорционально, поддерживая минимум 1 пиксель."""
    w, h = image.size
    return image.resize((max(1, round(w * factor)), max(1, round(h * factor))), Image.Resampling.LANCZOS)


def translate(image: Image.Image, dx_percent: float = 0, dy_percent: float = 0,
              background: str = "black") -> Image.Image:
    """Смещает содержимое внутри исходного холста с заполнением фона."""
    if background not in _BACKGROUND:
        raise ValueError("Unknown fill color")
    rgb = image.convert("RGB")
    dx = round(rgb.width * dx_percent / 100)
    dy = round(rgb.height * dy_percent / 100)
    return rgb.transform(rgb.size, Image.Transform.AFFINE,
                         (1, 0, -dx, 0, 1, -dy),
                         resample=Image.Resampling.NEAREST, fillcolor=_BACKGROUND[background])


_BACKGROUND = {"black": (0, 0, 0), "white": (255, 255, 255), "gray": (128, 128, 128)}


def grayscale_lightness(image: Image.Image) -> Image.Image:
    """Lightness HSL = (max(R,G,B) + min(R,G,B)) / 2."""
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    high = rgb.max(axis=2).astype(np.float32)
    low = rgb.min(axis=2).astype(np.float32)
    return Image.fromarray(((high + low) / 2).astype(np.uint8), "L")


def grayscale_red_channel(image: Image.Image) -> Image.Image:
    return image.convert("RGB").getchannel("R")


def grayscale_green_channel(image: Image.Image) -> Image.Image:
    return image.convert("RGB").getchannel("G")


def grayscale_blue_channel(image: Image.Image) -> Image.Image:
    return image.convert("RGB").getchannel("B")


def grayscale_custom_weights(image: Image.Image, r_weight: float = 0.333,
                             g_weight: float = 0.333, b_weight: float = 0.334,
                             normalize: bool = True) -> Image.Image:
    """Линейное смешивание каналов, округление вниз для сопоставимости."""
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    weights = np.array([r_weight, g_weight, b_weight], dtype=np.float32)
    if normalize:
        total = float(weights.sum())
        if total <= 0:
            raise ValueError("Sum of weights must be positive")
        weights = weights / total
    result = np.clip(rgb @ weights, 0, 255).astype(np.uint8)
    return Image.fromarray(result, "L")

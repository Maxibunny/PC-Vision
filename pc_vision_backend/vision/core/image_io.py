"""Безопасное чтение изображений и ограничение ресурсов сервера."""
import io
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 12_000_000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class InvalidImage(ValueError):
    pass


def read_image(uploaded, *, max_bytes=MAX_UPLOAD_BYTES):
    # Only trusted, private stored results may use the larger internal limit.
    if uploaded.size > max_bytes:
        raise InvalidImage(f"Файл превышает {max_bytes // (1024 * 1024)} МиБ")
    raw = uploaded.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise InvalidImage(f"Файл превышает {max_bytes // (1024 * 1024)} МиБ")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                actual_format = source.format
                if actual_format not in ALLOWED_FORMATS:
                    raise InvalidImage("Поддерживаются JPEG, PNG и WebP")
                if source.width * source.height > MAX_PIXELS:
                    raise InvalidImage("Изображение превышает 12 млн пикселей")
                allowed_mimes = {
                    "JPEG": {"image/jpeg", "image/jpg"},
                    "PNG": {"image/png"},
                    "WEBP": {"image/webp"},
                }
                declared = getattr(uploaded, "content_type", "") or ""
                if declared not in ("", "application/octet-stream", "image/*") and declared not in allowed_mimes[actual_format]:
                    raise InvalidImage("MIME файла не соответствует его формату")
                source.load()
                # EXIF ориентация применяется перед всеми методами.
                image = ImageOps.exif_transpose(source)
                # Сохраняем альфа-канал PNG/WebP для методов, умеющих RGBA.
                has_alpha = "A" in image.getbands() or "transparency" in image.info
                return image.convert("RGBA" if has_alpha else "RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImage("Файл повреждён или не является допустимым изображением") from exc


def as_data_uri(image: Image.Image, *, force_png: bool = False) -> str:
    import base64
    buffer = io.BytesIO()
    # Binary masks and contour overlays must not be lossy JPEG. Grayscale MASK
    # is kept as 8-bit L PNG, so 0/255 labels survive export and re-import.
    if force_png or "A" in image.getbands():
        image.save(buffer, format="PNG")
        mime = "image/png"
    else:
        image.convert("RGB").save(buffer, format="JPEG", quality=95)
        mime = "image/jpeg"
    return "data:" + mime + ";base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

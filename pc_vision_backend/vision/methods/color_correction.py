from PIL import Image
import numpy as np


def apply(
    pil_image: Image.Image,
    color_pairs=None,
    strength: float = 1.0,
    sigma: float = 80.0
) -> Image.Image:
    """
    Коррекция с опорными цветами.

    color_pairs:
    [
        ((Rsrc, Gsrc, Bsrc), (Rdst, Gdst, Bdst)),
        ...
    ]

    Идея:
    - можно указать одну или несколько пар цветов;
    - каждый пиксель получает цветовое смещение;
    - чем ближе пиксель к опорному цвету Rsrc, тем сильнее применяется переход к Rdst;
    - при нескольких парах коррекция смешивается по весам.
    """

    img = np.array(pil_image.convert("RGB")).astype(np.float32)

    if not color_pairs:
        return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

    prepared_pairs = []

    for src, dst in color_pairs:
        src_arr = np.array(src, dtype=np.float32)
        dst_arr = np.array(dst, dtype=np.float32)

        if src_arr.shape != (3,) or dst_arr.shape != (3,):
            continue

        delta = dst_arr - src_arr
        prepared_pairs.append((src_arr, delta))

    if not prepared_pairs:
        return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

    sigma = max(float(sigma), 1.0)
    strength = max(0.0, min(float(strength), 2.0))

    weighted_delta_sum = np.zeros_like(img, dtype=np.float32)
    weight_sum = np.zeros(img.shape[:2], dtype=np.float32)

    for src_arr, delta in prepared_pairs:
        diff = img - src_arr.reshape(1, 1, 3)
        dist_sq = np.sum(diff * diff, axis=2)

        weight = np.exp(-dist_sq / (2.0 * sigma * sigma)).astype(np.float32)

        weighted_delta_sum += weight[..., None] * delta.reshape(1, 1, 3)
        weight_sum += weight

    normalized_delta = weighted_delta_sum / (weight_sum[..., None] + 1e-6)

    # Дополнительное ограничение влияния: если пиксель далеко от всех Rsrc,
    # эффект почти не применяется.
    influence = np.clip(weight_sum, 0.0, 1.0)[..., None]

    corrected = img + normalized_delta * influence * strength
    corrected = np.clip(corrected, 0, 255).astype(np.uint8)

    return Image.fromarray(corrected)


def parse_color_pairs(raw: str):
    """
    Формат:
    #808080>#FFA0A0;#204060>#80B0FF

    Также поддерживается:
    128,128,128>255,160,160;32,64,96>128,176,255
    """

    if not raw:
        return []

    pairs = []

    chunks = [chunk.strip() for chunk in raw.split(";") if chunk.strip()]

    for chunk in chunks:
        if ">" not in chunk:
            continue

        src_raw, dst_raw = chunk.split(">", 1)

        src = parse_color(src_raw)
        dst = parse_color(dst_raw)

        if src is not None and dst is not None:
            pairs.append((src, dst))

    return pairs


def parse_color(raw: str):
    raw = raw.strip()

    try:
        if raw.startswith("#"):
            hex_value = raw[1:]

            if len(hex_value) == 8:
                # AARRGGBB или RRGGBBAA в UI нам не нужен,
                # берем последние 6 символов как RGB.
                hex_value = hex_value[-6:]

            if len(hex_value) != 6:
                return None

            r = int(hex_value[0:2], 16)
            g = int(hex_value[2:4], 16)
            b = int(hex_value[4:6], 16)

            return r, g, b

        parts = [int(x.strip()) for x in raw.split(",")]
        if len(parts) != 3:
            return None

        r, g, b = parts
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))

        return r, g, b

    except Exception:
        return None
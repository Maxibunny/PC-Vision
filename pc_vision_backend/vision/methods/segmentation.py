"""S06: explicit binary masks, deterministic clustering, region segmentation.

Conventions: display-referred 8-bit RGB, white (255) = foreground,
coordinates refer to EXIF-normalized original dimensions; sizes in pixels.
Masks are Pillow L (0/255); alpha results are RGBA with original alpha
multiplied by the estimated foreground coverage. No background restoration.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


def _gray(image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.ascontiguousarray(np.asarray(image.convert("RGB"))), cv2.COLOR_RGB2GRAY)


def _binary(image: Image.Image, threshold: int, invert: bool) -> np.ndarray:
    gray = _gray(image)
    flag = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    mask = cv2.threshold(gray, int(threshold), 255, flag)[1]
    if "A" in image.getbands():
        mask[np.asarray(image.getchannel("A")) == 0] = 0
    return mask


def _rgba(image: Image.Image) -> np.ndarray:
    return np.array(image.convert("RGBA"), dtype=np.uint8, copy=True)


def _mask(image: np.ndarray) -> Image.Image:
    return Image.fromarray(np.ascontiguousarray(image.astype(np.uint8)), "L")


def _components(image: Image.Image, threshold: int, invert: bool, min_area: int, connectivity: int):
    mask = _binary(image, threshold, invert)
    n, labels, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=connectivity)
    # cv2 stats area is foreground pixel count (not contour geometric area).
    ids = [i for i in range(1, n) if int(stats[i, cv2.CC_STAT_AREA]) >= min_area]
    ids.sort(key=lambda i: (-int(stats[i, cv2.CC_STAT_AREA]),
                            int(stats[i, cv2.CC_STAT_TOP]), int(stats[i, cv2.CC_STAT_LEFT])))
    return labels, stats, centers, ids


def component_metrics(image: Image.Image, threshold: int = 127, invert: bool = False,
                      min_area: int = 25, connectivity: int = 8, max_objects: int = 100) -> dict:
    _, stats, centers, ids = _components(image, threshold, invert, min_area, connectivity)
    shown = ids[:max_objects]
    return {
        "count": len(ids), "shown_count": len(shown),
        "total_area_px": sum(int(stats[i, cv2.CC_STAT_AREA]) for i in ids),
        "largest_area_px": int(stats[ids[0], cv2.CC_STAT_AREA]) if ids else 0,
        "objects": [
            {"area_px": int(stats[i, cv2.CC_STAT_AREA]),
             "x": int(stats[i, cv2.CC_STAT_LEFT]), "y": int(stats[i, cv2.CC_STAT_TOP]),
             "width": int(stats[i, cv2.CC_STAT_WIDTH]), "height": int(stats[i, cv2.CC_STAT_HEIGHT]),
             "cx": round(float(centers[i, 0]), 2), "cy": round(float(centers[i, 1]), 2)}
            for i in shown
        ],
    }


def connected_components(image: Image.Image, threshold: int = 127, invert: bool = False,
                         min_area: int = 25, connectivity: int = 8,
                         max_objects: int = 100) -> Image.Image:
    """Numbered object rectangles. API provides full per-object pixel statistics."""
    _, stats, centers, ids = _components(image, threshold, invert, min_area, connectivity)
    rgb = np.array(image.convert("RGB"), copy=True)
    for number, obj_id in enumerate(ids[:max_objects], 1):
        x, y, w, h, area = [int(s) for s in stats[obj_id]]
        cv2.rectangle(rgb, (x, y), (x + w - 1, y + h - 1), (255, 200, 30), 2)
        cx, cy = np.rint(centers[obj_id]).astype(int)
        cv2.circle(rgb, (cx, cy), 2, (255, 40, 40), -1)
        cv2.putText(rgb, str(number), (x, max(10, y - 3)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (255, 200, 30), 1, cv2.LINE_AA)
    result = Image.fromarray(rgb)
    if "A" in image.getbands():
        result.putalpha(image.getchannel("A"))
    return result


def remove_small_objects(image: Image.Image, threshold: int = 127, invert: bool = False,
                         min_area: int = 100, connectivity: int = 8) -> Image.Image:
    labels, _, _, ids = _components(image, threshold, invert, min_area, connectivity)
    # Background ID=0 never enters the result.
    return _mask((np.isin(labels, ids) * 255).astype(np.uint8))


def fill_holes(image: Image.Image, threshold: int = 127, invert: bool = False,
               max_hole_area: int = 10000, connectivity: int = 8) -> Image.Image:
    """Fill only enclosed dark components; never fill border-connected background."""
    src = _binary(image, threshold, invert)
    background = cv2.bitwise_not(src)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(background, connectivity=connectivity)
    border_ids = set(np.unique(np.concatenate((labels[0, :], labels[-1, :],
                                                labels[:, 0], labels[:, -1]))))
    out = src.copy()
    for i in range(1, n):
        if i not in border_ids and int(stats[i, cv2.CC_STAT_AREA]) <= max_hole_area:
            out[labels == i] = 255
    return _mask(out)


def color_mask_hsv(image: Image.Image, hue_min: int = 0, hue_max: int = 179,
                   saturation_min: int = 60, saturation_max: int = 255,
                   value_min: int = 40, value_max: int = 255) -> Image.Image:
    """OpenCV HSV hue 0..179, wraparound when hue_min > hue_max."""
    hsv = cv2.cvtColor(np.ascontiguousarray(np.asarray(image.convert("RGB"))), cv2.COLOR_RGB2HSV)
    if hue_min <= hue_max:
        out = cv2.inRange(hsv, (hue_min, saturation_min, value_min),
                          (hue_max, saturation_max, value_max))
    else:
        a = cv2.inRange(hsv, (0, saturation_min, value_min),
                        (hue_max, saturation_max, value_max))
        b = cv2.inRange(hsv, (hue_min, saturation_min, value_min),
                        (179, saturation_max, value_max))
        out = cv2.bitwise_or(a, b)
    if "A" in image.getbands():
        out[np.asarray(image.getchannel("A")) == 0] = 0
    return _mask(out)


def kmeans_segmentation(image: Image.Image, clusters: int = 5,
                        max_iterations: int = 15, max_samples: int = 12000) -> Image.Image:
    """Deterministic RGB K-means. Fits on sampled pixels, assigns all in chunks."""
    rgba = _rgba(image)
    data = rgba[:, :, :3].reshape(-1, 3).astype(np.float32)
    sample_indices = np.linspace(0, len(data) - 1, min(max_samples, len(data)), dtype=np.int64)
    samples = data[sample_indices]
    # Farthest-first initialization: deterministic, avoids global OpenCV RNG.
    centers = [samples[0].copy()]
    nearest = ((samples - centers[0]) ** 2).sum(axis=1)
    for _ in range(clusters - 1):
        idx = int(nearest.argmax())
        centers.append(samples[idx].copy())
        nearest = np.minimum(nearest, ((samples - centers[-1]) ** 2).sum(axis=1))
    cent = np.stack(centers)
    for _ in range(max_iterations):
        dist = ((samples[:, None, :] - cent[None, :, :]) ** 2).sum(axis=2)
        labels = dist.argmin(axis=1)
        updated = cent.copy()
        for i in range(clusters):
            group = samples[labels == i]
            if len(group):
                updated[i] = group.mean(axis=0)
        if float(np.abs(updated - cent).max()) < 0.25:
            cent = updated
            break
        cent = updated
    rgb = np.empty_like(data, dtype=np.uint8)
    for start in range(0, len(data), 60000):
        block = data[start:start + 60000]
        dist = ((block[:, None, :] - cent[None, :, :]) ** 2).sum(axis=2)
        rgb[start:start + len(block)] = np.rint(cent[dist.argmin(axis=1)]).clip(0, 255).astype(np.uint8)
    rgba[:, :, :3] = rgb.reshape(rgba.shape[:2] + (3,))
    return Image.fromarray(rgba if "A" in image.getbands() else rgba[:, :, :3])


def region_growing(image: Image.Image, seed_x_percent: float = 50,
                   seed_y_percent: float = 50, tolerance: int = 20,
                   connectivity: int = 8) -> Image.Image:
    rgb = np.ascontiguousarray(np.asarray(image.convert("RGB"))).copy()
    h, w = rgb.shape[:2]
    x = min(w - 1, max(0, round((w - 1) * seed_x_percent / 100)))
    y = min(h - 1, max(0, round((h - 1) * seed_y_percent / 100)))
    mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    if "A" in image.getbands():
        mask[1:-1, 1:-1][np.asarray(image.getchannel("A")) == 0] = 1
    flags = connectivity | cv2.FLOODFILL_FIXED_RANGE | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    cv2.floodFill(rgb, mask, (x, y), (0, 0, 0),
                  (tolerance,) * 3, (tolerance,) * 3, flags)
    return _mask(np.where(mask[1:-1, 1:-1] == 255, 255, 0))


def grabcut_foreground(image: Image.Image, rect_left: float = 10,
                       rect_top: float = 10, rect_right: float = 90,
                       rect_bottom: float = 90, iterations: int = 3,
                       feather_radius: float = 0) -> Image.Image:
    """GrabCut initialized by internal rectangle; outside is certain background."""
    rgba = _rgba(image)
    h, w = rgba.shape[:2]
    if w < 16 or h < 16:
        raise ValueError("GrabCut требует изображение не меньше 16×16 пикселей")
    x0 = max(1, min(w - 3, round(w * rect_left / 100)))
    y0 = max(1, min(h - 3, round(h * rect_top / 100)))
    x1 = max(x0 + 2, min(w - 1, round(w * rect_right / 100)))
    y1 = max(y0 + 2, min(h - 1, round(h * rect_bottom / 100)))
    if x1 - x0 < 2 or y1 - y0 < 2:
        raise ValueError("Прямоугольник GrabCut слишком мал")
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    mask = np.zeros((h, w), np.uint8)
    bg = np.zeros((1, 65), np.float64)
    fg = np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, (x0, y0, x1 - x0, y1 - y0), bg, fg,
                iterations, cv2.GC_INIT_WITH_RECT)
    alpha_mask = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    if feather_radius > 0:
        alpha_mask = cv2.GaussianBlur(alpha_mask, (0, 0), feather_radius)
    rgba[:, :, 3] = np.rint(rgba[:, :, 3].astype(np.float32) * (alpha_mask.astype(np.float32) / 255)).astype(np.uint8)
    return Image.fromarray(rgba)


def brightness_alpha(image: Image.Image, threshold: int = 127,
                     softness: int = 15, invert: bool = False) -> Image.Image:
    """Transparent background by luma key, NOT semantic foreground extraction."""
    rgba = _rgba(image)
    luma = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
    if softness:
        coverage = np.clip((luma - threshold) / float(softness) + 0.5, 0, 1)
    else:
        coverage = (luma > threshold).astype(np.float32)
    if invert:
        coverage = 1.0 - coverage
    rgba[:, :, 3] = np.rint(rgba[:, :, 3] * coverage).astype(np.uint8)
    return Image.fromarray(rgba)


def watershed_split(image: Image.Image, threshold: int = 127,
                    invert: bool = False, peak_ratio: float = 0.40,
                    kernel_size: int = 3) -> Image.Image:
    """Watershed for touching bright objects; outline watershed boundaries."""
    src = _binary(image, threshold, invert)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    cleaned = cv2.morphologyEx(src, cv2.MORPH_OPEN, ker)
    if not np.any(cleaned):
        return image.copy()
    sure_bg = cv2.dilate(cleaned, ker, iterations=2)
    dist = cv2.distanceTransform(cleaned, cv2.DIST_L2, 5)
    _, sure_fg = cv2.threshold(dist, peak_ratio * float(dist.max()), 255, 0)
    sure_fg = sure_fg.astype(np.uint8)
    unknown = cv2.subtract(sure_bg, sure_fg)
    _, markers = cv2.connectedComponents(sure_fg)
    markers = markers.astype(np.int32) + 1
    markers[unknown > 0] = 0
    rgb = np.array(image.convert("RGB"), copy=True)
    cv2.watershed(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), markers)
    # Avoid painting frame boundary; only mark separating contours within scene.
    boundary = markers == -1
    boundary[0, :] = boundary[-1, :] = False
    boundary[:, 0] = boundary[:, -1] = False
    rgb[boundary] = (240, 50, 60)
    result = Image.fromarray(rgb)
    if "A" in image.getbands():
        result.putalpha(image.getchannel("A"))
    return result

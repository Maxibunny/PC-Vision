"""S09: reproducible document scanning (8-bit sRGB, no fabricated corners).

All corner coordinates use the *original* image; manual coordinates are percent.
OpenCV only; OCR lives in a separate optional-executable module.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


class DocumentNotFound(ValueError):
    """No defensible page quadrilateral: user should specify four corners."""


def _rgb(image: Image.Image) -> np.ndarray:
    rgba = np.asarray(image.convert('RGBA'), np.uint8)
    # Transparent areas are paper white, rather than arbitrary hidden RGB.
    alpha = rgba[:, :, 3:4].astype(np.float32) / 255.0
    return np.clip(np.rint(rgba[:, :, :3] * alpha + 255 * (1 - alpha)), 0, 255).astype(np.uint8)


def _image(rgb: np.ndarray, info: dict | None = None) -> Image.Image:
    out = Image.fromarray(np.ascontiguousarray(rgb), 'RGB')
    if info:
        out.info.update(info)
    return out


def _order_quad(points: np.ndarray) -> np.ndarray:
    """Clockwise TL,TR,BR,BL, robust for mildly rotated pages."""
    points = np.asarray(points, np.float32).reshape(4, 2)
    centre = points.mean(axis=0)
    by_angle = points[np.argsort(np.arctan2(points[:, 1] - centre[1],
                                             points[:, 0] - centre[0]))]
    first = np.argmin(by_angle.sum(axis=1))
    ordered = np.roll(by_angle, -first, axis=0)
    # At TL the next point on the clockwise contour must be TR, not BL.
    if ordered[1, 0] < ordered[3, 0]:
        ordered = ordered[[0, 3, 2, 1]]
    return ordered


def _valid_quad(quad: np.ndarray, width: int, height: int, minimum_fraction=0.05) -> bool:
    if not np.isfinite(quad).all():
        return False
    if (quad[:, 0] < 0).any() or (quad[:, 0] > width - 1).any() or (quad[:, 1] < 0).any() or (quad[:, 1] > height - 1).any():
        return False
    contour = quad.astype(np.float32).reshape(-1, 1, 2)
    return bool(cv2.isContourConvex(contour) and
                cv2.contourArea(contour) >= width * height * minimum_fraction and
                min(np.linalg.norm(quad - np.roll(quad, -1, axis=0), axis=1)) >= 10)


def find_document_corners(image: Image.Image, *, min_area_percent: float = 15) -> np.ndarray:
    """Candidate selection from Canny + Otsu; reject full-image rectangle artifacts."""
    rgb = _rgb(image)
    h, w = rgb.shape[:2]
    if min(h, w) < 64:
        raise DocumentNotFound('Стороны изображения для поиска листа должны быть не менее 64 px')
    ratio = min(1., 1200 / max(w, h))
    small = cv2.resize(rgb, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA) if ratio < 1 else rgb
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 45, 135)
    _, binary = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    candidates = []
    for mask in (cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1), binary, cv2.bitwise_not(binary)):
        found, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(found, key=cv2.contourArea, reverse=True)[:35]:
            area = cv2.contourArea(contour)
            fraction = area / (small.shape[0] * small.shape[1])
            if not min_area_percent / 100 <= fraction <= 0.975:
                continue
            perimeter = cv2.arcLength(contour, True)
            if perimeter <= 0:
                continue
            hull = cv2.convexHull(contour)
            for epsilon in (0.015, 0.025, 0.04):
                polygon = cv2.approxPolyDP(hull, epsilon * cv2.arcLength(hull, True), True)
                if len(polygon) != 4:
                    continue
                quad = _order_quad(polygon[:, 0, :] / ratio)
                if not _valid_quad(quad, w, h, min_area_percent / 100):
                    continue
                # The dominant page usually has the greatest valid area.
                candidates.append((float(cv2.contourArea(quad.reshape(4, 1, 2))), quad))
    if not candidates:
        raise DocumentNotFound('Границы листа не найдены уверенно. Выберите четыре угла вручную.')
    return max(candidates, key=lambda item: item[0])[1]


def _manual_corners(image: Image.Image, params: dict) -> np.ndarray:
    keys = (('tl_x', 'tl_y'), ('tr_x', 'tr_y'), ('br_x', 'br_y'), ('bl_x', 'bl_y'))
    points = np.float32([[(params[kx] / 100) * (image.width - 1),
                          (params[ky] / 100) * (image.height - 1)] for kx, ky in keys])
    # DO NOT silently reorder a self-intersecting/manual wrong-order quadrilateral.
    if not _valid_quad(points, image.width, image.height):
        raise DocumentNotFound('Четыре угла должны задавать выпуклый лист внутри изображения, по часовой стрелке.')
    return points


def _corners(image: Image.Image, params: dict):
    return (find_document_corners(image, min_area_percent=params.get('min_area_percent', 15))
            if params.get('corner_mode', 'auto') == 'auto' else _manual_corners(image, params))


def _corner_metadata(image: Image.Image, quad: np.ndarray) -> dict:
    return {'corners_percent': [{'x': round(float(x) / max(1, image.width - 1) * 100, 2),
                                 'y': round(float(y) / max(1, image.height - 1) * 100, 2)} for x, y in quad],
            'coverage_percent': round(float(cv2.contourArea(quad.reshape(4, 1, 2)) /
                                           (image.width * image.height) * 100), 2),
            'source_width': image.width, 'source_height': image.height}


def document_borders(image: Image.Image, *, min_area_percent=15):
    quad = find_document_corners(image, min_area_percent=min_area_percent)
    output = _rgb(image)
    points = np.rint(quad).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(output, [points], True, (23, 235, 135), 3, cv2.LINE_AA)
    for i, (x, y) in enumerate(quad):
        cv2.circle(output, (int(round(x)), int(round(y))), 8, (255, 80, 40), -1, cv2.LINE_AA)
        cv2.putText(output, str(i + 1), (int(x) + 8, int(y) + 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 80, 255), 2, cv2.LINE_AA)
    meta = _corner_metadata(image, quad)
    return _image(output, {'pcvision_document': meta,
                           'pcvision_feature_metrics': {'kind': 'document', 'count': 1, 'drawn_count': 1,
                             'units': 'px', 'details': [{'label': 'Площадь листа, %', 'value': str(meta['coverage_percent'])}]}})


def _warp(image: Image.Image, quad: np.ndarray, max_side: int) -> Image.Image:
    tl, tr, br, bl = quad
    width = int(round(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl))))
    height = int(round(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr))))
    if min(width, height) < 20:
        raise DocumentNotFound('Выбранный лист слишком мал для исправления перспективы')
    scale = min(1, max_side / max(width, height))
    width = max(20, round(width * scale))
    height = max(20, round(height * scale))
    if width * height > 4_000_000:
        raise ValueError('Размер скана слишком велик')
    dst = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    matrix = cv2.getPerspectiveTransform(np.float32(quad), dst)
    warped = cv2.warpPerspective(_rgb(image), matrix, (width, height),
                                 flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                 borderValue=(255, 255, 255))
    return _image(warped)


def perspective_document(image: Image.Image, *, corner_mode='auto', min_area_percent=15,
                         tl_x=5., tl_y=5., tr_x=95., tr_y=5.,
                         br_x=95., br_y=95., bl_x=5., bl_y=95., max_side=1800):
    params = locals().copy()
    quad = _corners(image, params)
    scan = _warp(image, quad, max_side)
    scan.info['pcvision_document'] = _corner_metadata(image, quad)
    return scan


def shadow_clean(image: Image.Image, *, strength=0.85, blur_radius=41):
    rgb = _rgb(image)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    light = lab[:, :, 0]
    background = cv2.GaussianBlur(light, (0, 0), sigmaX=blur_radius, sigmaY=blur_radius)
    corrected = cv2.divide(light, np.maximum(background, 8).astype(np.uint8), scale=245)
    lab[:, :, 0] = cv2.addWeighted(light, 1 - strength, corrected, strength, 0)
    return _image(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))


def document_threshold(image: Image.Image, *, mode='adaptive_gaussian', block_size=31, c=12,
                       invert=False):
    gray = cv2.cvtColor(_rgb(image), cv2.COLOR_RGB2GRAY)
    if mode == 'otsu':
        _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        adaptive = cv2.ADAPTIVE_THRESH_GAUSSIAN_C if mode == 'adaptive_gaussian' else cv2.ADAPTIVE_THRESH_MEAN_C
        bw = cv2.adaptiveThreshold(gray, 255, adaptive, cv2.THRESH_BINARY,
                                   block_size, c)
    if invert:
        bw = cv2.bitwise_not(bw)
    return Image.fromarray(bw, 'L')


def _estimate_deskew_angle(gray: np.ndarray, max_angle: float) -> float:
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    _, ink = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    lines = cv2.HoughLinesP(ink, 1, np.pi / 1800, threshold=max(25, gray.shape[1] // 12),
                            minLineLength=max(25, gray.shape[1] // 8), maxLineGap=15)
    if lines is None:
        return 0.
    candidates = []
    for x1, y1, x2, y2 in lines[:, 0]:
        theta = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        theta = (theta + 90) % 180 - 90
        if abs(theta) <= max_angle:
            candidates.append((theta, float(np.hypot(x2 - x1, y2 - y1))))
    if len(candidates) < 2:
        return 0.
    angles, lengths = np.array(candidates).T
    sorting = np.argsort(angles)
    median = float(angles[sorting[np.searchsorted(np.cumsum(lengths[sorting]),
                                                 lengths.sum() / 2)]])
    return median if abs(median) >= 0.15 else 0.


def deskew_document(image: Image.Image, *, max_angle=12):
    rgb = _rgb(image)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    angle = _estimate_deskew_angle(gray, max_angle)
    if angle:
        centre = (image.width / 2, image.height / 2)
        matrix = cv2.getRotationMatrix2D(centre, angle, 1)
        rgb = cv2.warpAffine(rgb, matrix, (image.width, image.height),
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    out = _image(rgb)
    out.info['pcvision_document'] = {'deskew_correction_degrees': round(angle, 2)}
    return out


def enhance_text(image: Image.Image, *, sharpen=1., denoise=2):
    rgb = _rgb(image)
    if denoise > 0:
        rgb = cv2.fastNlMeansDenoisingColored(rgb, None, float(denoise), float(denoise), 7, 15)
    blur = cv2.GaussianBlur(rgb, (0, 0), 1.0)
    return _image(cv2.addWeighted(rgb, 1 + sharpen, blur, -sharpen, 0))


def text_regions(image: Image.Image, *, min_area=80, max_regions=60, mode='overlay'):
    gray = cv2.cvtColor(_rgb(image), cv2.COLOR_RGB2GRAY)
    mask = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                cv2.THRESH_BINARY_INV, 31, 12)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(7, image.width // 45), 3))
    merged = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w * h >= min_area and w >= 8 and h >= 3 and w / max(1, h) >= 1.3:
            boxes.append((x, y, w, h))
    boxes.sort(key=lambda p: (p[1] // max(1, image.height // 40), p[0]))
    shown = boxes[:max_regions]
    rgb = _rgb(image)
    if mode == 'mask':
        canvas = np.zeros_like(mask)
        for x, y, w, h in shown:
            cv2.rectangle(canvas, (x, y), (x + w - 1, y + h - 1), 255, -1)
        out = Image.fromarray(canvas, 'L')
    else:
        for x, y, w, h in shown:
            cv2.rectangle(rgb, (x, y), (x + w - 1, y + h - 1), (255, 115, 20), 2)
        out = _image(rgb)
    out.info['pcvision_feature_metrics'] = {'kind': 'text_regions', 'count': len(boxes),
        'drawn_count': len(shown), 'units': 'px', 'details': [
            {'label': 'Показано областей', 'value': str(len(shown))}]}
    return out


def document_scan(image: Image.Image, *, corner_mode='auto', min_area_percent=15,
                  tl_x=5., tl_y=5., tr_x=95., tr_y=5.,
                  br_x=95., br_y=95., bl_x=5., bl_y=95., max_side=1800,
                  color_mode='bw', shadow_strength=0.8, threshold_block=31, threshold_c=12,
                  deskew_after_warp=True):
    source = locals().copy()
    corners = _corners(image, source)
    transformed = _warp(image, corners, max_side)
    if deskew_after_warp:
        transformed = deskew_document(transformed)
    if shadow_strength > 0:
        transformed = shadow_clean(transformed, strength=shadow_strength)
    if color_mode == 'bw':
        transformed = document_threshold(transformed, block_size=threshold_block, c=threshold_c)
    elif color_mode == 'gray':
        transformed = transformed.convert('L')
    transformed.info['pcvision_document'] = _corner_metadata(image, corners)
    return transformed

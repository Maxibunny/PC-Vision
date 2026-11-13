"""S08: reproducible feature and geometric detectors over 8-bit image coordinates.

Coordinates, lengths, radii and areas are measured in source-image pixels. No
physical-world calibration or semantic object recognition is implied.

Every operation returns a PIL overlay with optional *response-only* statistics in
Image.info['pcvision_feature_metrics']. This avoids performing expensive detector
computations a second time in the HTTP controller.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


_GREEN = (36, 235, 135)
_ORANGE = (255, 140, 45)
_CYAN = (50, 205, 255)


def _prepare(image: Image.Image):
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    rgb = rgba[..., :3].copy()
    alpha = rgba[..., 3].copy()
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    # Hidden pixels must not create spurious corners or lines.
    valid = alpha >= 128
    gray[~valid] = 0
    return rgb, gray, alpha, valid, "A" in image.getbands()


def _finish(rgb, alpha, has_alpha, kind: str, count: int, drawn: int, details=None):
    out = np.dstack((rgb, alpha)) if has_alpha else rgb
    image = Image.fromarray(out, "RGBA" if has_alpha else "RGB")
    image.info["pcvision_feature_metrics"] = {
        "kind": kind, "count": int(count), "drawn_count": int(drawn),
        "details": details or [], "units": "px",
    }
    return image


def _points(image, points, max_keypoints, *, size=3, kind="keypoints", details=None):
    rgb, _, alpha, valid, has_alpha = _prepare(image)
    points = list(points)
    total = len(points)
    drawn = 0
    for x, y in points[:max_keypoints]:
        x, y = int(round(x)), int(round(y))
        if not (0 <= x < image.width and 0 <= y < image.height and valid[y, x]):
            continue
        cv2.circle(rgb, (x, y), size, _ORANGE, 1, cv2.LINE_AA)
        cv2.circle(rgb, (x, y), 1, _CYAN, -1, cv2.LINE_AA)
        drawn += 1
    return _finish(rgb, alpha, has_alpha, kind, total, drawn, details)


def _sorted_keypoints(keypoints):
    # KeyPoint response ordering may vary when OpenCV changes input traversal.
    return sorted(keypoints, key=lambda kp: (-kp.response, round(kp.pt[1], 3), round(kp.pt[0], 3)))


def harris_corners(image, *, max_keypoints=200, block_size=3, aperture_size=3,
                   k=0.04, quality=0.01, min_distance=7):
    rgb, gray, _, valid, _ = _prepare(image)
    if min(gray.shape) < max(block_size, aperture_size) + 2:
        return _points(image, [], max_keypoints)
    response = cv2.cornerHarris(np.float32(gray) / 255, block_size, aperture_size, k)
    response[~valid] = 0
    peak = float(response.max())
    if peak <= 0:
        return _points(image, [], max_keypoints)
    maxima = cv2.dilate(response, np.ones((3, 3), np.uint8))
    yy, xx = np.where((response >= peak * quality) & (response >= maxima) & valid)
    # Retain strongest candidates BEFORE converting large arrays to Python tuples.
    if xx.size > 12000:
        scores = response[yy, xx]
        indices = np.argpartition(scores, -12000)[-12000:]
        yy, xx = yy[indices], xx[indices]
    # NMS with minimum distance; bounded candidate scanning for latency.
    candidates = sorted(zip(xx.tolist(), yy.tolist()),
                        key=lambda pt: (-float(response[pt[1], pt[0]]), pt[1], pt[0]))[:12000]
    selected = []
    r2 = min_distance * min_distance
    for x, y in candidates:
        if all((x - sx) ** 2 + (y - sy) ** 2 >= r2 for sx, sy in selected):
            selected.append((x, y))
            if len(selected) >= max_keypoints:
                break
    return _points(image, selected, max_keypoints, details=[{"label": "Алгоритм", "value": "Harris + NMS"}])


def shi_tomasi_corners(image, *, max_keypoints=200, quality=0.01, min_distance=7,
                       block_size=3):
    _, gray, _, valid, _ = _prepare(image)
    if min(gray.shape) < block_size:
        return _points(image, [], max_keypoints)
    p = cv2.goodFeaturesToTrack(gray, maxCorners=max_keypoints, qualityLevel=quality,
                                minDistance=min_distance, mask=valid.astype(np.uint8) * 255,
                                blockSize=block_size, useHarrisDetector=False)
    return _points(image, [] if p is None else p.reshape(-1, 2), max_keypoints)


def fast_features(image, *, max_keypoints=350, threshold=20, nonmax=True):
    _, gray, _, valid, _ = _prepare(image)
    detector = cv2.FastFeatureDetector_create(threshold=threshold, nonmaxSuppression=nonmax)
    keypoints = _sorted_keypoints(detector.detect(gray, valid.astype(np.uint8) * 255))
    return _points(image, [kp.pt for kp in keypoints], max_keypoints)


def orb_features(image, *, max_keypoints=500, scale_factor=1.2, levels=8, fast_threshold=20):
    _, gray, _, valid, _ = _prepare(image)
    if min(gray.shape) < 24:
        return _points(image, [], max_keypoints)
    detector = cv2.ORB_create(nfeatures=max_keypoints, scaleFactor=scale_factor,
                              nlevels=levels, fastThreshold=fast_threshold)
    keypoints, descriptors = detector.detectAndCompute(gray, valid.astype(np.uint8) * 255)
    keypoints = _sorted_keypoints(keypoints)
    return _points(image, [kp.pt for kp in keypoints], max_keypoints,
                   details=[{"label": "Дескриптор", "value": "ORB / binary (32 bytes)"},
                            {"label": "Вычислено", "value": str(0 if descriptors is None else len(descriptors))}])


def akaze_features(image, *, max_keypoints=400, threshold=0.001):
    _, gray, _, valid, _ = _prepare(image)
    if min(gray.shape) < 24:
        return _points(image, [], max_keypoints)
    detector = cv2.AKAZE_create(threshold=threshold)
    keypoints, _ = detector.detectAndCompute(gray, valid.astype(np.uint8) * 255)
    keypoints = _sorted_keypoints(keypoints)
    return _points(image, [kp.pt for kp in keypoints], max_keypoints,
                   details=[{"label": "Дескриптор", "value": "AKAZE / M-LDB"}])


def sift_features(image, *, max_keypoints=400, contrast_threshold=0.04, edge_threshold=10):
    if not hasattr(cv2, "SIFT_create"):
        raise ValueError("SIFT не включён в установленную сборку OpenCV")
    _, gray, _, valid, _ = _prepare(image)
    detector = cv2.SIFT_create(nfeatures=max_keypoints,
                               contrastThreshold=contrast_threshold, edgeThreshold=edge_threshold)
    keypoints, _ = detector.detectAndCompute(gray, valid.astype(np.uint8) * 255)
    keypoints = _sorted_keypoints(keypoints)
    return _points(image, [kp.pt for kp in keypoints], max_keypoints,
                   details=[{"label": "Дескриптор", "value": "SIFT / float32 (128 dimensions)"}])


def hough_lines(image, *, canny_low=70, canny_high=160, votes=45,
                min_line_length=35, max_line_gap=10, max_lines=80):
    rgb, gray, alpha, valid, has_alpha = _prepare(image)
    edges = cv2.Canny(gray, canny_low, canny_high)
    edges[~valid] = 0
    raw = cv2.HoughLinesP(edges, rho=1, theta=np.pi / 180, threshold=votes,
                          minLineLength=min_line_length, maxLineGap=max_line_gap)
    segments = [] if raw is None else [tuple(map(int, a)) for a in raw.reshape(-1, 4)]
    segments.sort(key=lambda t: (-(t[2] - t[0]) ** 2 - (t[3] - t[1]) ** 2, *t))
    for x1, y1, x2, y2 in segments[:max_lines]:
        cv2.line(rgb, (x1, y1), (x2, y2), _ORANGE, 2, cv2.LINE_AA)
    return _finish(rgb, alpha, has_alpha, "lines", len(segments), min(max_lines, len(segments)),
                   [{"label": "Длина", "value": "px"}])


def hough_circles(image, *, min_distance=25, canny_high=120,
                  accumulator_threshold=25, min_radius=5, max_radius=80, max_circles=60):
    rgb, gray, alpha, valid, has_alpha = _prepare(image)
    if min(gray.shape) < 16:
        return _finish(rgb, alpha, has_alpha, "circles", 0, 0)
    gray = cv2.medianBlur(gray, 5)
    result = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1, minDist=min_distance,
                             param1=canny_high, param2=accumulator_threshold,
                             minRadius=min_radius, maxRadius=max_radius)
    circles = [] if result is None else [tuple(map(float, c)) for c in result[0]]
    circles.sort(key=lambda t: (-t[2], t[1], t[0]))
    for x, y, r in circles[:max_circles]:
        center = (int(round(x)), int(round(y)))
        cv2.circle(rgb, center, int(round(r)), _ORANGE, 2, cv2.LINE_AA)
        cv2.circle(rgb, center, 2, _CYAN, -1, cv2.LINE_AA)
    return _finish(rgb, alpha, has_alpha, "circles", len(circles), min(max_circles, len(circles)),
                   [{"label": "Радиусы", "value": "px"}])


def shape_analysis(image, *, foreground_dark=False, min_area=80, epsilon_percent=2,
                   max_objects=50):
    rgb, gray, alpha, valid, has_alpha = _prepare(image)
    if not valid.any():
        return _finish(rgb, alpha, has_alpha, "shapes", 0, 0)
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if foreground_dark:
        bw = cv2.bitwise_not(bw)
    bw[~valid] = 0
    contours, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    objects = [(float(cv2.contourArea(c)), c) for c in contours]
    objects = [row for row in objects if row[0] >= min_area]
    objects.sort(key=lambda row: (-row[0], cv2.boundingRect(row[1])[1], cv2.boundingRect(row[1])[0]))
    counts = {"Треугольники": 0, "Прямоугольники": 0, "Окружности (прибл.)": 0, "Другие": 0}
    for area, contour in objects:
        perimeter = float(cv2.arcLength(contour, True))
        approx = cv2.approxPolyDP(contour, max(0.5, perimeter * epsilon_percent / 100), True)
        circularity = (4 * np.pi * area / (perimeter * perimeter)) if perimeter else 0
        if len(approx) == 3:
            label = "Треугольники"
        elif len(approx) == 4:
            label = "Прямоугольники"
        elif len(approx) >= 6 and circularity > 0.80:
            label = "Окружности (прибл.)"
        else:
            label = "Другие"
        counts[label] += 1
    for area, contour in objects[:max_objects]:
        cv2.drawContours(rgb, [contour], -1, _ORANGE, 2, cv2.LINE_AA)
        moment = cv2.moments(contour)
        if moment["m00"]:
            x = int(round(moment["m10"] / moment["m00"]))
            y = int(round(moment["m01"] / moment["m00"]))
            cv2.circle(rgb, (x, y), 3, _CYAN, -1, cv2.LINE_AA)
            cv2.putText(rgb, f"{int(round(area))}px2", (max(0, x - 20), max(10, y - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, _GREEN, 1, cv2.LINE_AA)
    return _finish(rgb, alpha, has_alpha, "shapes", len(objects), min(max_objects, len(objects)),
                   [{"label": key, "value": str(value)} for key, value in counts.items()] +
                   [{"label": "Площадь", "value": "px² (контурная)"}])

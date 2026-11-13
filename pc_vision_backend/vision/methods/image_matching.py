"""S08 — two-image feature matching and projective registration.

The reference (first image) defines the output coordinate system; a second
image is matched/warped *to* that reference. This is 2D planar/pure-rotation
registration, not 3D reconstruction or object recognition. No source is mutated.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


class RegistrationFailed(ValueError):
    """Recoverable failure: input lacks enough reliable planar correspondences."""


@dataclass
class MatchResult:
    reference_points: list
    moving_points: list
    good_matches: list
    inliers: np.ndarray
    homography: np.ndarray | None
    reprojection_median_px: float | None
    keypoints_ref: int
    keypoints_moving: int


def _gray_with_mask(image: Image.Image):
    rgba = np.asarray(image.convert('RGBA'), dtype=np.uint8)
    rgb = np.ascontiguousarray(rgba[:, :, :3])
    mask = np.ascontiguousarray((rgba[:, :, 3] >= 128).astype(np.uint8) * 255)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gray[mask == 0] = 0
    return gray, mask


def _visible_rgb(image: Image.Image):
    rgba = np.asarray(image.convert('RGBA'), dtype=np.uint8)
    color = rgba[:, :, :3].astype(np.float32)
    opacity = (rgba[:, :, 3:4] / 255.0).astype(np.float32)
    # Explicit neutral background: hidden RGB must not leak into visualization.
    return np.ascontiguousarray(np.rint(color * opacity + 235 * (1 - opacity)).astype('uint8'))


def _detector(name: str, features: int):
    if name == 'orb':
        return cv2.ORB_create(nfeatures=features, edgeThreshold=15, patchSize=31, fastThreshold=12), cv2.NORM_HAMMING
    if name == 'akaze':
        return cv2.AKAZE_create(threshold=0.0008), cv2.NORM_HAMMING
    if name == 'sift':
        if not hasattr(cv2, 'SIFT_create'):
            raise RegistrationFailed('В установленной OpenCV недоступен SIFT')
        return cv2.SIFT_create(nfeatures=features), cv2.NORM_L2
    raise ValueError('Неизвестный алгоритм признаков')


def _bounded_detect(image, detector, maximum):
    gray, mask = _gray_with_mask(image)
    if min(gray.shape) < 40 or np.count_nonzero(mask) < 1600:
        return [], None
    keypoints, desc = detector.detectAndCompute(gray, mask)
    if desc is None or not keypoints:
        return [], None
    order = sorted(range(len(keypoints)), key=lambda i:
                   (-keypoints[i].response, round(keypoints[i].pt[1], 3), round(keypoints[i].pt[0], 3)))[:maximum]
    return [keypoints[i] for i in order], np.ascontiguousarray(desc[order])


def _ratio_matches(descriptors_a, descriptors_b, norm, ratio):
    if descriptors_a is None or descriptors_b is None or len(descriptors_b) < 2:
        return []
    matcher = cv2.BFMatcher(normType=norm, crossCheck=False)
    candidates = matcher.knnMatch(descriptors_a, descriptors_b, k=2)
    return [first for pair in candidates if len(pair) == 2
            for first, second in [pair] if first.distance < ratio * second.distance]


def calculate_matches(reference: Image.Image, moving: Image.Image, *,
                      detector='orb', max_features=1200, ratio=0.75,
                      mutual=True, ransac_threshold=3.0):
    """Matches moving -> reference; RANSAC inlier mask is aligned to good_matches."""
    method, norm = _detector(detector, max_features)
    points_ref, desc_ref = _bounded_detect(reference, method, max_features)
    points_moving, desc_moving = _bounded_detect(moving, method, max_features)

    # Matching direction: query on moving image, train on reference image.
    forward = _ratio_matches(desc_moving, desc_ref, norm, ratio)
    if mutual and forward:
        backward = _ratio_matches(desc_ref, desc_moving, norm, ratio)
        reverse_pairs = {(m.trainIdx, m.queryIdx) for m in backward}
        forward = [m for m in forward if (m.queryIdx, m.trainIdx) in reverse_pairs]
    # Defend against duplicate training indices; one-to-one correspondences.
    forward.sort(key=lambda m: (m.distance, m.queryIdx, m.trainIdx))
    used_ref = set()
    used_moving = set()
    good = []
    for m in forward:
        if m.queryIdx in used_moving or m.trainIdx in used_ref:
            continue
        good.append(m)
        used_moving.add(m.queryIdx)
        used_ref.add(m.trainIdx)

    h = None
    mask = np.zeros(len(good), dtype=bool)
    median = None
    if len(good) >= 4:
        src = np.float32([points_moving[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        dst = np.float32([points_ref[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
        estimated, ransac_mask = cv2.findHomography(
            src, dst, cv2.RANSAC, ransac_threshold, maxIters=2500, confidence=0.995)
        if estimated is not None and ransac_mask is not None and np.isfinite(estimated).all():
            proposed_mask = ransac_mask.reshape(-1).astype(bool)
            if proposed_mask.sum() >= 4 and _sensible_homography(estimated, reference, moving):
                h = estimated
                mask = proposed_mask
                transformed = cv2.perspectiveTransform(src, h).reshape(-1, 2)
                errors = np.linalg.norm(transformed - dst.reshape(-1, 2), axis=1)
                median = float(np.median(errors[mask]))
    return MatchResult(points_ref, points_moving, good, mask, h, median,
                       len(points_ref), len(points_moving))


def _sensible_homography(h, reference, moving):
    if not np.isfinite(h).all() or abs(np.linalg.det(h)) < 1e-12:
        return False
    w, ht = moving.size
    corners = np.float32([[0, 0], [w - 1, 0], [w - 1, ht - 1], [0, ht - 1]]).reshape(-1, 1, 2)
    projected = cv2.perspectiveTransform(corners, h).reshape(-1, 2)
    if not np.isfinite(projected).all():
        return False
    limit = 15 * max(reference.size)
    if np.max(np.abs(projected)) > limit:
        return False
    area = abs(cv2.contourArea(np.float32(projected)))
    return 0.01 <= area / (reference.width * reference.height) <= 30.0


def _metrics(matches: MatchResult, algorithm: str, kind: str, drawn: int):
    inliers = int(matches.inliers.sum())
    ratio = inliers / len(matches.good_matches) if matches.good_matches else 0
    entries = [
        {'label': 'Алгоритм', 'value': algorithm.upper()},
        {'label': 'Точки изображения A', 'value': str(matches.keypoints_ref)},
        {'label': 'Точки изображения B', 'value': str(matches.keypoints_moving)},
        {'label': 'После ratio/mutual', 'value': str(len(matches.good_matches))},
        {'label': 'RANSAC inliers', 'value': f'{inliers} ({ratio * 100:.1f}%)'},
        {'label': 'Медианная ошибка', 'value': f'{matches.reprojection_median_px:.2f} px'
         if matches.reprojection_median_px is not None else 'Нет устойчивой модели'},
    ]
    if matches.homography is None:
        entries.append({'label': 'Статус', 'value': 'Надёжная гомография не найдена'})
    return {'kind': kind, 'count': len(matches.good_matches),
            'drawn_count': drawn, 'units': 'px', 'details': entries}


def match_features(reference, *, secondary_image, detector='orb', max_features=1200,
                   ratio=0.75, mutual=True, ransac_threshold=3.0,
                   max_matches=120, inliers_only=True):
    matches = calculate_matches(reference, secondary_image, detector=detector,
                                max_features=max_features, ratio=ratio, mutual=mutual,
                                ransac_threshold=ransac_threshold)
    # Keep image order A | B; matches query on moving B, train on reference A.
    good = [m for j, m in enumerate(matches.good_matches)
            if not inliers_only or matches.inliers[j]]
    selected = good[:max_matches]
    lines = [cv2.DMatch(_queryIdx=m.trainIdx, _trainIdx=m.queryIdx,
                        _imgIdx=0, _distance=m.distance) for m in selected]
    rendered = cv2.drawMatches(
        _visible_rgb(reference), matches.reference_points,
        _visible_rgb(secondary_image), matches.moving_points,
        lines, None, matchColor=(42, 224, 106), singlePointColor=(255, 160, 45),
        flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
    output = Image.fromarray(rendered)
    output.info['pcvision_feature_metrics'] = _metrics(matches, detector, 'matches', len(selected))
    return output


def align_homography(reference, *, secondary_image, detector='orb', max_features=1500,
                     ratio=0.75, mutual=True, ransac_threshold=3.0,
                     min_inliers=10, min_inlier_ratio=0.35, mode='aligned', alpha=0.5):
    matches = calculate_matches(reference, secondary_image, detector=detector,
                                max_features=max_features, ratio=ratio, mutual=mutual,
                                ransac_threshold=ransac_threshold)
    count = len(matches.good_matches)
    n_inliers = int(matches.inliers.sum())
    spatial_ok = False
    if matches.homography is not None and n_inliers >= 4:
        moving_xy = np.float32([matches.moving_points[m.queryIdx].pt
                                for j, m in enumerate(matches.good_matches) if matches.inliers[j]])
        reference_xy = np.float32([matches.reference_points[m.trainIdx].pt
                                   for j, m in enumerate(matches.good_matches) if matches.inliers[j]])
        # A tiny cluster of inliers cannot justify warping the full image.
        spatial_ok = (
            cv2.contourArea(cv2.convexHull(moving_xy)) >= 0.005 * secondary_image.width * secondary_image.height
            and cv2.contourArea(cv2.convexHull(reference_xy)) >= 0.005 * reference.width * reference.height
        )
    if (matches.homography is None or count == 0 or n_inliers < min_inliers
            or n_inliers / count < min_inlier_ratio or not spatial_ok):
        raise RegistrationFailed(
            f'Недостаточно согласованных точек для выравнивания: {n_inliers} из {count}. '
            'Выберите изображения одной плоской сцены с перекрытием и фактурой.')
    # Warp B to coordinate system of A. Last channel is *coverage* mask;
    # transparent outside the footprint, without inventing pixels.
    rgba = np.asarray(secondary_image.convert('RGBA'), dtype=np.uint8)
    warped = cv2.warpPerspective(rgba, matches.homography, reference.size,
                                 flags=cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_CONSTANT,
                                 borderValue=(0, 0, 0, 0))
    coverage = warped[..., 3] > 0
    if not coverage.any():
        raise RegistrationFailed('Преобразование не имеет области перекрытия изображений')
    if mode == 'aligned':
        result = Image.fromarray(warped, 'RGBA')
    else:
        original = np.asarray(reference.convert('RGBA'), dtype=np.uint8)
        out = original.copy()
        both = coverage & (original[..., 3] > 0)
        if mode == 'overlay':
            blended = np.clip((1 - alpha) * original[..., :3].astype(np.float32)
                              + alpha * warped[..., :3].astype(np.float32), 0, 255).astype(np.uint8)
            out[both, :3] = blended[both]
        elif mode == 'difference':
            difference = cv2.absdiff(original[..., :3], warped[..., :3])
            out[both, :3] = difference[both]
            out[~both, :3] = 0
            out[~both, 3] = 0
        else:
            raise ValueError('Неизвестный режим выравнивания')
        result = Image.fromarray(out, 'RGBA')
    result.info['pcvision_feature_metrics'] = _metrics(matches, detector, 'alignment', n_inliers)
    return result

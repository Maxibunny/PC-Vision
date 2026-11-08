"""S05: reproducible binary segmentation, morphology, edges and contours.

Inputs are 8-bit display-referred sRGB (or L); foreground = 255 (white).
MASK outputs are Pillow ``L`` with exactly 0/255, serialized losslessly as PNG.
No pixel-level manipulation is performed on image alpha in this stage:
binary masks intentionally discard input alpha; overlays retain it unchanged.

Algorithm references: OpenCV threshold/adaptiveThreshold, morphologyEx, Canny,
Sobel/Laplacian and findContours. Contour areas use geometric cv2.contourArea
(not a count of raster pixels).
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


def _gray(image: Image.Image) -> np.ndarray:
    if image.mode in ("L", "LA"):
        return np.ascontiguousarray(np.asarray(image.getchannel("L"), dtype=np.uint8))
    rgb = np.ascontiguousarray(np.asarray(image.convert("RGB"), dtype=np.uint8))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


def _mask(data: np.ndarray) -> Image.Image:
    """Ensure binary result without fractional gray pixels."""
    return Image.fromarray(np.ascontiguousarray(data, dtype=np.uint8))


def _threshold(gray: np.ndarray, cutoff: int, invert: bool) -> np.ndarray:
    kind = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    return cv2.threshold(gray, cutoff, 255, kind)[1]


def global_threshold(image: Image.Image, threshold: int = 127,
                     invert: bool = False) -> Image.Image:
    """Strict threshold: grayscale > T -> white (or inverse)."""
    return _mask(_threshold(_gray(image), threshold, invert))


def otsu_threshold(image: Image.Image, blur_size: int = 1,
                   invert: bool = False) -> Image.Image:
    """Otsu global histogram criterion; optional mild Gaussian denoise."""
    gray = _gray(image)
    if blur_size > 1:
        gray = cv2.GaussianBlur(gray, (blur_size, blur_size), 0,
                                borderType=cv2.BORDER_REFLECT_101)
    flag = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    _, out = cv2.threshold(gray, 0, 255, flag | cv2.THRESH_OTSU)
    return _mask(out)


def _adaptive(image: Image.Image, method: int, block_size: int,
              c_offset: float, invert: bool) -> Image.Image:
    kind = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    return _mask(cv2.adaptiveThreshold(_gray(image), 255, method, kind,
                                      block_size, c_offset))


def adaptive_mean_threshold(image: Image.Image, block_size: int = 15,
                            c_offset: float = 5.0, invert: bool = False) -> Image.Image:
    """Locally mean-weighted threshold (local mean - C)."""
    return _adaptive(image, cv2.ADAPTIVE_THRESH_MEAN_C, block_size, c_offset, invert)


def adaptive_gaussian_threshold(image: Image.Image, block_size: int = 15,
                                c_offset: float = 5.0, invert: bool = False) -> Image.Image:
    """Locally Gaussian-weighted threshold (weighted mean - C)."""
    return _adaptive(image, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, block_size, c_offset, invert)


_SHAPES = {"rect": cv2.MORPH_RECT, "ellipse": cv2.MORPH_ELLIPSE, "cross": cv2.MORPH_CROSS}
_OPERATIONS = {
    "erosion": cv2.MORPH_ERODE,
    "dilation": cv2.MORPH_DILATE,
    "opening": cv2.MORPH_OPEN,
    "closing": cv2.MORPH_CLOSE,
    "morph_gradient": cv2.MORPH_GRADIENT,
}


def _morph(image: Image.Image, operation: str, input_threshold: int, invert: bool,
           kernel_size: int, kernel_shape: str, iterations: int) -> Image.Image:
    binary = _threshold(_gray(image), input_threshold, invert)
    kernel = cv2.getStructuringElement(_SHAPES[kernel_shape], (kernel_size, kernel_size))
    # OpenCV's morphology default boundary values are operation-neutral:
    # white for erosion and black for dilation. No wraparound occurs.
    result = cv2.morphologyEx(binary, _OPERATIONS[operation], kernel,
                              iterations=iterations, borderType=cv2.BORDER_CONSTANT)
    return _mask(result)


def erosion(image: Image.Image, input_threshold: int = 127, invert: bool = False,
            kernel_size: int = 3, kernel_shape: str = "ellipse", iterations: int = 1) -> Image.Image:
    return _morph(image, "erosion", input_threshold, invert, kernel_size, kernel_shape, iterations)


def dilation(image: Image.Image, input_threshold: int = 127, invert: bool = False,
             kernel_size: int = 3, kernel_shape: str = "ellipse", iterations: int = 1) -> Image.Image:
    return _morph(image, "dilation", input_threshold, invert, kernel_size, kernel_shape, iterations)


def opening(image: Image.Image, input_threshold: int = 127, invert: bool = False,
            kernel_size: int = 3, kernel_shape: str = "ellipse", iterations: int = 1) -> Image.Image:
    return _morph(image, "opening", input_threshold, invert, kernel_size, kernel_shape, iterations)


def closing(image: Image.Image, input_threshold: int = 127, invert: bool = False,
            kernel_size: int = 3, kernel_shape: str = "ellipse", iterations: int = 1) -> Image.Image:
    return _morph(image, "closing", input_threshold, invert, kernel_size, kernel_shape, iterations)


def morph_gradient(image: Image.Image, input_threshold: int = 127, invert: bool = False,
                   kernel_size: int = 3, kernel_shape: str = "ellipse", iterations: int = 1) -> Image.Image:
    return _morph(image, "morph_gradient", input_threshold, invert, kernel_size, kernel_shape, iterations)


def _gradient_image(values: np.ndarray, gain: float, threshold: int) -> Image.Image:
    # Fixed absolute scale across images, not per-image min-max normalization.
    scaled = np.clip(values * gain, 0, 255).astype(np.uint8)
    if threshold > 0:
        scaled = cv2.threshold(scaled, threshold, 255, cv2.THRESH_BINARY)[1]
    return Image.fromarray(scaled)


def sobel_edges(image: Image.Image, kernel_size: int = 3, gain: float = 0.5,
                threshold: int = 0) -> Image.Image:
    gray = _gray(image)
    dx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=kernel_size,
                   borderType=cv2.BORDER_REPLICATE)
    dy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=kernel_size,
                   borderType=cv2.BORDER_REPLICATE)
    return _gradient_image(cv2.magnitude(dx, dy), gain, threshold)


def laplacian_edges(image: Image.Image, kernel_size: int = 3, gain: float = 0.5,
                    threshold: int = 0) -> Image.Image:
    response = cv2.Laplacian(_gray(image), cv2.CV_32F, ksize=kernel_size,
                             borderType=cv2.BORDER_REPLICATE)
    return _gradient_image(np.abs(response), gain, threshold)


def canny_edges(image: Image.Image, low_threshold: int = 50, high_threshold: int = 150,
                aperture_size: int = 3, l2_gradient: bool = True,
                blur_size: int = 3) -> Image.Image:
    gray = _gray(image)
    if blur_size > 1:
        gray = cv2.GaussianBlur(gray, (blur_size, blur_size), 0)
    return _mask(cv2.Canny(gray, low_threshold, high_threshold,
                           apertureSize=aperture_size, L2gradient=l2_gradient))


def _contour_overlay(image: Image.Image, draw: str, input_threshold: int,
                     invert: bool, min_area: int, max_objects: int,
                     thickness: int) -> Image.Image:
    mask = _threshold(_gray(image), input_threshold, invert)
    # EXTERNAL means no duplicated interior holes; segmentation of white
    # connected regions is represented by their outer contours only.
    found, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    found = [c for c in found if cv2.contourArea(c) >= min_area]
    # Largest-first with stable tie-breaking; bounding box/hull is deterministic.
    found.sort(key=lambda c: (-cv2.contourArea(c), *cv2.boundingRect(c)))
    found = found[:max_objects]
    alpha = image.getchannel("A") if "A" in image.getbands() else None
    rgb = np.array(image.convert("RGB"), dtype=np.uint8, copy=True, order="C")
    for contour in found:
        if draw == "boxes":
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(rgb, (x, y), (x + w - 1, y + h - 1), (25, 235, 95), thickness)
        else:
            hull = cv2.convexHull(contour)
            cv2.drawContours(rgb, [hull], -1, (25, 235, 95), thickness, lineType=cv2.LINE_8)
    out = Image.fromarray(rgb)
    if alpha is not None:
        out.putalpha(alpha)
    return out


def contour_boxes(image: Image.Image, input_threshold: int = 127,
                  invert: bool = False, min_area: int = 40,
                  max_objects: int = 50, thickness: int = 2) -> Image.Image:
    """Bounding rectangles of up to max_objects largest outer contours."""
    return _contour_overlay(image, "boxes", input_threshold, invert,
                            min_area, max_objects, thickness)


def contour_hulls(image: Image.Image, input_threshold: int = 127,
                  invert: bool = False, min_area: int = 40,
                  max_objects: int = 50, thickness: int = 2) -> Image.Image:
    """Convex hulls of outer contours. Not instance segmentation."""
    return _contour_overlay(image, "hulls", input_threshold, invert,
                            min_area, max_objects, thickness)

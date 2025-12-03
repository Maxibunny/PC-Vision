# vision/methods/brightness_spline.py
"""
brightness_spline.apply(pil_image: Image.Image, points=None) -> PIL.Image.Image

Метод "Коррекция яркости (сплайн)":
Позволяет управлять яркостью изображения через контрольные точки.
График интерполируется кубическим сплайном.
points — список опорных точек [(x1, y1), (x2, y2), ...]
"""

from PIL import Image
import numpy as np

def cubic_spline(points, x):
    points = sorted(points)
    n = len(points) - 1
    a = [p[1] for p in points]
    h = [points[i+1][0] - points[i][0] for i in range(n)]
    
    alpha = [0]*(n+1)
    for i in range(1, n):
        alpha[i] = (3/h[i])*(a[i+1]-a[i]) - (3/h[i-1])*(a[i]-a[i-1])
    
    c = [0]*(n+1)
    l = [1]*(n+1)
    mu = [0]*(n+1)
    z = [0]*(n+1)
    
    for i in range(1, n):
        l[i] = 2*(points[i+1][0]-points[i-1][0]) - h[i-1]*mu[i-1]
        mu[i] = h[i]/l[i]
        z[i] = (alpha[i]-h[i-1]*z[i-1])/l[i]
    
    b = [0]*n
    d = [0]*n
    for j in range(n-1, -1, -1):
        c[j] = z[j]-mu[j]*c[j+1]
        b[j] = (a[j+1]-a[j])/h[j] - h[j]*(c[j+1]+2*c[j])/3
        d[j] = (c[j+1]-c[j])/(3*h[j])
    
    for i in range(n):
        if points[i][0] <= x <= points[i+1][0]:
            dx = x - points[i][0]
            return a[i] + b[i]*dx + c[i]*dx**2 + d[i]*dx**3
    return points[0][1] if x < points[0][0] else points[-1][1]

def apply(pil_image: Image.Image, points=None) -> Image.Image:
    if points is None:
        points = [(0, 0), (128, 128), (255, 255)]
    points = sorted(points)
    
    # строим LUT
    lut = np.zeros(256, dtype=np.uint8)
    for i in range(256):
        lut[i] = np.clip(cubic_spline(points, i), 0, 255)
    
    if pil_image.mode == "RGB":
        arr = np.array(pil_image)
        corrected = np.zeros_like(arr)
        for c in range(3):
            corrected[..., c] = lut[arr[..., c]]
        return Image.fromarray(corrected)
    else:
        img = np.array(pil_image.convert("L"))
        corrected = lut[img]
        return Image.fromarray(corrected)

import cv2
import numpy as np


def clip_box(dst_shape, src_shape, x, y):
    h, w = src_shape[:2]
    X0 = max(x, 0)
    Y0 = max(y, 0)
    X1 = min(x + w, dst_shape[1])
    Y1 = min(y + h, dst_shape[0])
    if X1 <= X0 or Y1 <= Y0:
        return None
    return X0, Y0, X1, Y1


def over(dst, src, x, y, gain=1.0):
    box = clip_box(dst.shape, src.shape, x, y)
    if box is None or gain <= 0.0:
        return
    X0, Y0, X1, Y1 = box
    s = src[Y0 - y:Y1 - y, X0 - x:X1 - x]
    d = dst[Y0:Y1, X0:X1]
    a = s[..., 3:4].astype(np.float32) * (gain / 255.0)
    rgb = s[..., :3].astype(np.float32) * gain
    d[...] = np.clip(rgb + d.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)


def add(dst, rgb_f32, x, y, gain=1.0):
    box = clip_box(dst.shape, rgb_f32.shape, x, y)
    if box is None or gain <= 0.0:
        return
    X0, Y0, X1, Y1 = box
    s = rgb_f32[Y0 - y:Y1 - y, X0 - x:X1 - x]
    d = dst[Y0:Y1, X0:X1]
    d[...] = np.clip(d.astype(np.float32) + s * gain, 0, 255).astype(np.uint8)


def premultiplied(rgb_f32, alpha_f32):
    out = np.empty(alpha_f32.shape + (4,), dtype=np.uint8)
    out[..., :3] = np.clip(rgb_f32, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha_f32 * 255.0, 0, 255).astype(np.uint8)
    return out


def blur_rgba(layer, sigma):
    if sigma < 0.35:
        return layer
    return cv2.GaussianBlur(layer, (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)


def soft_rect(width, height, color, alpha, feather):
    pad = int(feather * 3)
    canvas = np.zeros((height + pad * 2, width + pad * 2), dtype=np.float32)
    canvas[pad:pad + height, pad:pad + width] = 1.0
    canvas = cv2.GaussianBlur(canvas, (0, 0), max(feather, 0.5))
    out = np.zeros(canvas.shape + (4,), dtype=np.uint8)
    out[..., :3] = (np.asarray(color, dtype=np.float32) * canvas[..., None] * alpha).astype(
        np.uint8
    )
    out[..., 3] = (canvas * alpha * 255.0).astype(np.uint8)
    return out, pad


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)

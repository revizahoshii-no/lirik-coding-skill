import math

import numpy as np


def rotation(roll, yaw, pitch):
    cr, sr = math.cos(roll), math.sin(roll)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]])
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]])
    return rz @ ry @ rx


def homography(state, width, height, focal_ratio):
    x, y, logz, roll, yaw, pitch, lock, off_x, off_y = state
    focal = focal_ratio * width
    z = math.exp(logz)
    r = rotation(roll, yaw, pitch)
    dist = focal / z
    m = np.array(
        [
            [r[0, 0], r[0, 1], 0.0],
            [r[1, 0], r[1, 1], 0.0],
            [r[2, 0], r[2, 1], dist],
        ]
    )
    k = np.array(
        [
            [focal, 0.0, width / 2.0 + lock * off_x],
            [0.0, focal, height / 2.0 + lock * off_y],
            [0.0, 0.0, 1.0],
        ]
    )
    t = np.array([[1.0, 0.0, -x], [0.0, 1.0, -y], [0.0, 0.0, 1.0]])
    return k @ m @ t


def apply(h, points):
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    ones = np.ones((pts.shape[0], 1))
    out = np.hstack([pts, ones]) @ h.T
    w = out[:, 2:3]
    w = np.where(np.abs(w) < 1e-9, 1e-9, w)
    return out[:, :2] / w


def visible_box(h, width, height, margin, plate_w, plate_h):
    inv = np.linalg.inv(h)
    corners = [(0, 0), (width, 0), (width, height), (0, height)]
    pts = apply(inv, corners)
    pad_x = (pts[:, 0].max() - pts[:, 0].min()) * margin
    pad_y = (pts[:, 1].max() - pts[:, 1].min()) * margin
    x0 = int(math.floor(max(pts[:, 0].min() - pad_x, 0)))
    y0 = int(math.floor(max(pts[:, 1].min() - pad_y, 0)))
    x1 = int(math.ceil(min(pts[:, 0].max() + pad_x, plate_w)))
    y1 = int(math.ceil(min(pts[:, 1].max() + pad_y, plate_h)))
    if x1 <= x0 or y1 <= y0:
        return 0, 0, min(plate_w, 8), min(plate_h, 8)
    return x0, y0, x1, y1


def local_scale(h, px, py):
    base, right, down = apply(h, [(px, py), (px + 1.0, py), (px, py + 1.0)])
    return max(
        math.hypot(right[0] - base[0], right[1] - base[1]),
        math.hypot(down[0] - base[0], down[1] - base[1]),
    )

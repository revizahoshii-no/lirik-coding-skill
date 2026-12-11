import cv2
import numpy as np

from .blend import smoothstep


class Lens:
    def __init__(self, cfg, duration):
        self.cfg = cfg
        self.duration = duration
        w, h = cfg.width, cfg.height
        xs = (np.arange(w, dtype=np.float32) - w / 2.0) / (w / 2.0)
        ys = (np.arange(h, dtype=np.float32) - h / 2.0) / (h / 2.0)
        r = np.sqrt(xs[None, :] ** 2 + ys[:, None] ** 2)
        falloff = np.clip(r - 0.35, 0.0, 1.0) ** 1.6
        self.vignette = (1.0 - cfg.vignette * falloff).astype(np.float32)[..., None]
        rng = np.random.default_rng(cfg.seed + 3)
        self.noise = [
            (rng.standard_normal((h // 2, w // 2)) * 255.0 * cfg.grain).astype(np.float32)
            for _ in range(4)
        ]
        self.rows = np.arange(h, dtype=np.float32)

    def fade(self, t):
        cfg = self.cfg
        head = float(smoothstep(t / max(cfg.fade_in, 1e-3)))
        tail = 1.0 - float(smoothstep((t - (self.duration - cfg.fade_out)) / max(cfg.fade_out, 1e-3)))
        return head * tail

    def dof(self, img, state):
        cfg = self.cfg
        strength = cfg.dof * state[10]
        if strength <= 0.02:
            return img
        h, w = img.shape[:2]
        lock = state[6]
        center = h / 2.0 + lock * state[8]
        band = 0.10 * h
        fall = 0.30 * h
        weight = smoothstep((np.abs(self.rows - center) - band) / fall) * 0.92 * min(strength, 1.0)
        small = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        sigma = max(w / 1080.0 * 5.5, 1.5)
        small = cv2.GaussianBlur(small, (0, 0), sigma)
        blurred = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
        wt = weight.astype(np.float32)[:, None, None]
        return img + (blurred - img) * wt

    def bloom(self, img, gain):
        cfg = self.cfg
        if cfg.bloom <= 0.0:
            return img
        h, w = img.shape[:2]
        small = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        bright = np.clip(small - 110.0, 0.0, None)
        tight = cv2.GaussianBlur(bright, (0, 0), w / 1080.0 * 7.0)
        wide = cv2.GaussianBlur(bright, (0, 0), w / 1080.0 * 22.0)
        glow = tight * 0.55 + wide * 0.75
        glow = cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR)
        return img + glow * (cfg.bloom * gain)

    def process(self, img, state, t, energy, frame_index):
        cfg = self.cfg
        img = self.dof(img, state)
        img = self.bloom(img, 0.85 + 0.3 * energy)
        img = img * self.vignette
        if cfg.grain > 0.0:
            noise = cv2.resize(
                self.noise[frame_index % len(self.noise)], (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR
            )
            img = img + noise[..., None]
        img = img * self.fade(t)
        return np.clip(img, 0.0, 255.0).astype(np.uint8)

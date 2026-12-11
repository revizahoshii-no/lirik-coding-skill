import math

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import fonts
from .blend import add, over, premultiplied, smoothstep, soft_rect
from .glyphs import stamp
from .plate import token_color
from .theme import rgb

POP_FLASH = 0.62


def mix_white(color, amount):
    return np.asarray(color, dtype=np.float32) * (1.0 - amount) + 255.0 * amount


def sprite(radius):
    size = int(radius * 4) | 1
    ax = np.arange(size, dtype=np.float32) - size // 2
    g = np.exp(-(ax[None, :] ** 2 + ax[:, None] ** 2) / (2.0 * (radius * 0.9) ** 2))
    return g[..., None]


class Effects:
    def __init__(self, cfg, tl, plate, analysis):
        self.cfg = cfg
        self.tl = tl
        self.plate = plate
        self.layout = plate.layout
        self.theme = plate.theme
        self.analysis = analysis
        lay = self.layout
        F = lay.F
        band, pad = soft_rect(
            lay.plate_w - lay.sidebar_w,
            lay.line_h,
            self.theme["band"],
            0.46,
            max(F * 0.05, 1.0),
        )
        self.band = band
        self.band_pad = pad
        self.sprites = {r: sprite(r) for r in (max(F * 0.016, 1.5), max(F * 0.03, 2.0), max(F * 0.05, 2.5))}
        self.sprite_keys = sorted(self.sprites)
        self.init_particles()
        self.badges = {}
        self.popups = {}
        self.term_bg = self.build_term_bg() if tl.terminal else None
        self.glyph_white = {}

    def init_particles(self):
        cfg = self.cfg
        lay = self.layout
        rng = np.random.default_rng(cfg.seed + 11)
        rows = []
        for line in self.tl.lines:
            cy = lay.line_center(line.index)
            for k, ch in enumerate(line.code):
                if ch == " " or rng.random() > 0.55 * cfg.particles:
                    continue
                color = mix_white(token_color(self.theme, line.types[k]), 0.35)
                rows.append(
                    (
                        line.char_t[k],
                        lay.text_x0 + (k + 0.5) * lay.adv,
                        cy + rng.uniform(-0.32, 0.2) * lay.F,
                        rng.uniform(-0.08, 0.7) * lay.F,
                        rng.uniform(-0.95, -0.2) * lay.F,
                        rng.uniform(0.8, 1.8),
                        int(rng.integers(0, 3)),
                        rng.uniform(0, 6.28),
                        color[0],
                        color[1],
                        color[2],
                    )
                )
        rows.sort(key=lambda r: r[0])
        self.particles = np.array(rows, dtype=np.float64) if rows else np.zeros((0, 11))

    def draw_particles(self, canvas, ox, oy, t):
        p = self.particles
        if len(p) == 0:
            return
        lo = int(np.searchsorted(p[:, 0], t - 1.9, side="left"))
        hi = int(np.searchsorted(p[:, 0], t, side="right"))
        h, w = canvas.shape[:2]
        for row in p[lo:hi]:
            age = t - row[0]
            if age >= row[5]:
                continue
            fade = (1.0 - age / row[5]) ** 1.6 * min(age / 0.08, 1.0)
            x = row[1] + row[3] * age + math.sin(row[7] + age * 3.0) * self.layout.F * 0.03 - ox
            y = row[2] + row[4] * age - oy
            spr = self.sprites[self.sprite_keys[int(row[6])]]
            half = spr.shape[0] // 2
            if x < -half or y < -half or x > w + half or y > h + half:
                continue
            add(canvas, spr * np.array(row[8:11], dtype=np.float32), int(x) - half, int(y) - half, 0.8 * fade)

    def draw_band(self, canvas, ox, oy, focus, gain):
        lay = self.layout
        top = lay.code_top + focus * lay.line_h
        over(
            canvas,
            self.band,
            lay.sidebar_w - self.band_pad - ox,
            int(round(top - self.band_pad - oy)),
            gain,
        )

    def draw_reflection(self, canvas, ox, oy, layer, idx, x_clip, gain):
        if gain <= 0.01:
            return
        lay = self.layout
        sx, sy = lay.strip_origin(idx, layer.base.shape[1])
        mirror = int(lay.baseline_local() + lay.F * 0.32)
        text_rows = layer.base[:mirror, :x_clip]
        if text_rows.size == 0:
            return
        flipped = text_rows[::-1].copy()
        depth = flipped.shape[0]
        ramp = np.clip(1.0 - np.arange(depth, dtype=np.float32) / (lay.F * 1.15), 0.0, 1.0) ** 1.8
        scaled = (flipped.astype(np.float32) * ramp[:, None, None]).astype(np.uint8)
        scaled = cv2.GaussianBlur(scaled, (0, 0), max(lay.F * 0.02, 0.6))
        over(canvas, scaled, sx - ox, sy + mirror - oy, 0.24 * gain)

    def word_patch(self, line, k0, k1, pad):
        lay = self.layout
        w = int((k1 - k0) * lay.adv + 2 * pad)
        acc = np.zeros((lay.strip_h, w, 3), dtype=np.float32)
        alpha = np.zeros((lay.strip_h, w), dtype=np.float32)
        base_y = lay.baseline_local()
        for k in range(k0, k1):
            stamp(acc, alpha, self.plate.glyphs.get(line.code[k]), pad + (k - k0) * lay.adv, base_y, (1.0, 1.0, 1.0))
        return alpha

    def draw_word_pill(self, canvas, ox, oy, line, layer, k0, k1, color, strength, gain):
        if k1 <= k0 or gain <= 0.02 or strength <= 0.02:
            return
        lay = self.layout
        F = lay.F
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        pill_w = int((k1 - k0) * lay.adv + F * 0.34)
        pill_h = int(F * 1.08)
        pill, pad_p = soft_rect(pill_w, pill_h, tuple(int(c) for c in color), 0.13 * strength, F * 0.06)
        baseline = sy + lay.baseline_local()
        over(
            canvas,
            pill,
            int(sx + layer.x_text + k0 * lay.adv - F * 0.17 - pad_p - ox),
            int(baseline - F * 0.84 - pad_p - oy),
            gain,
        )

    def draw_word_glow(self, canvas, ox, oy, line, layer, k0, k1, color, strength, gain):
        if k1 <= k0 or gain <= 0.02 or strength <= 0.02:
            return
        lay = self.layout
        F = lay.F
        pad = int(F * 0.9)
        mask = self.word_patch(line, k0, k1, pad)
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        px = sx + layer.x_text + int(round(k0 * lay.adv)) - pad - ox
        py = sy - oy
        near = cv2.GaussianBlur(mask, (0, 0), F * 0.085)
        far = cv2.GaussianBlur(mask, (0, 0), F * 0.26)
        col = np.asarray(color, dtype=np.float32)
        glow = (near[..., None] * 0.95 + far[..., None] * 0.55) * col * strength
        add(canvas, glow, px, py, gain)

    def draw_pop_chars(self, canvas, ox, oy, line, layer, full, started, t):
        lay = self.layout
        cfg = self.cfg
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        baseline = sy + lay.baseline_local()
        for k in range(full, started):
            ch = line.code[k]
            glyph = self.plate.glyphs_italic.get(ch) if line.types[k] == "comment" else self.plate.glyphs.get(ch)
            if glyph is None:
                continue
            p = min(max((t - line.char_t[k]) / max(cfg.char_fade, 1e-3), 0.0), 1.0)
            pop = line.is_pop_start(k)
            scale = 1.0 + (cfg.pop_scale - 1.0) * (1.0 - smoothstep(p * 1.15)) ** 1.5 if pop else 1.0
            flash = (1.0 - p) ** 2 * POP_FLASH if pop else (1.0 - p) * 0.25
            color = mix_white(token_color(self.theme, line.types[k]), flash)
            alpha = float(smoothstep(p * 1.4))
            mask, gx, gy = glyph
            x_origin = sx + layer.x_text + k * lay.adv
            cx = x_origin + lay.adv * 0.5
            cy = baseline - lay.F * 0.3
            ox_s = cx + (x_origin - cx) * scale + gx * scale
            oy_s = cy + (baseline - cy) * scale + gy * scale
            new_w = max(int(round(mask.shape[1] * scale)), 1)
            new_h = max(int(round(mask.shape[0] * scale)), 1)
            scaled = cv2.resize(mask, (new_w, new_h), interpolation=cv2.INTER_LINEAR) if scale != 1.0 else mask
            cov = scaled.astype(np.float32) / 255.0
            patch = (cov[..., None] * color).astype(np.float32)
            add(canvas, patch, int(round(ox_s - ox)), int(round(oy_s - oy)), alpha)

    def draw_cursor(self, canvas, ox, oy, line, layer, pos, color, visible, pulse):
        if visible <= 0.01:
            return
        lay = self.layout
        F = lay.F
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        baseline = sy + lay.baseline_local()
        x = sx + layer.x_text + pos * lay.adv - F * 0.03
        width = max(F * 0.085, 2.0)
        top = baseline - F * 0.86
        bottom = baseline + F * 0.24
        pad = int(F * 0.7)
        w = int(width + 2 * pad)
        h = int(bottom - top + 2 * pad)
        core = np.zeros((h, w), dtype=np.float32)
        cv2.rectangle(core, (pad, pad), (int(pad + width), int(pad + bottom - top)), 1.0, -1)
        halo = cv2.GaussianBlur(core, (0, 0), F * 0.11) * (1.0 + 0.5 * pulse)
        wide = cv2.GaussianBlur(core, (0, 0), F * 0.3) * 0.5
        glow = (halo[..., None] * 1.1 + wide[..., None]) * np.asarray(color, dtype=np.float32)
        white = core[..., None] * np.asarray(rgb(self.theme["cursor"]), dtype=np.float32)
        px = int(round(x - pad - ox))
        py = int(round(top - pad - oy))
        add(canvas, glow, px, py, visible)
        add(canvas, white, px, py, visible)

    def draw_squiggles(self, canvas, ox, oy, line, layer, t, gain):
        if not line.squiggles:
            return
        lay = self.layout
        F = lay.F
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        baseline = sy + lay.baseline_local()
        for sq in line.squiggles:
            t_app = float(sq.get("t", line.end_t + 0.12))
            prog = float(smoothstep((t - t_app) / 0.45))
            if prog <= 0.0:
                continue
            c0, c1 = int(sq["from"]), int(sq["to"])
            kind = sq.get("severity", "error")
            color = np.asarray(self.theme["diag"].get(kind, self.theme["diag"]["error"]), dtype=np.float32)
            x0 = sx + layer.x_text + c0 * lay.adv
            width = (c1 - c0) * lay.adv
            h = int(F * 0.5)
            w = int(width + F * 0.4)
            mask = np.zeros((h, w), dtype=np.uint8)
            amp = F * 0.045
            period = F * 0.2
            xs = np.arange(0, width * prog, 1.5)
            ys = h * 0.5 + amp * np.sign(np.sin(xs / period * 2 * math.pi)) * 0
            ys = h * 0.5 + amp * np.sin(xs / period * 2 * math.pi)
            pts = np.stack([xs + F * 0.2, ys], axis=1).astype(np.int32).reshape(-1, 1, 2)
            if len(pts) > 1:
                cv2.polylines(mask, [pts], False, 255, max(int(F * 0.04), 1), cv2.LINE_AA)
            cov = cv2.GaussianBlur(mask, (0, 0), 0.7).astype(np.float32) / 255.0
            patch = cov[..., None] * color
            glow = cv2.GaussianBlur(cov, (0, 0), F * 0.05)[..., None] * color * 0.6
            add(canvas, patch + glow, int(x0 - F * 0.2 - ox), int(baseline + F * 0.12 - oy), gain)

    def badge_patch(self, line):
        key = line.index
        if key in self.badges:
            return self.badges[key]
        spec = line.badge
        F = self.layout.F
        kind = spec.get("kind", "info")
        color = rgb(self.theme["diag"].get(kind, self.theme["diag"]["info"]))
        font = fonts.load("ui_bold", F * 0.34)
        text = spec["text"]
        tw = int(font.getlength(text))
        ss = 3
        h = int(F * 0.62) * ss
        icon_w = int(F * 0.42) * ss
        w = tw * ss + icon_w + int(F * 0.5) * ss
        bg = rgb(self.theme["bg"])
        fill = tuple(int(c * 0.2 + b * 0.8) for c, b in zip(color, bg))
        image = Image.new("RGB", (w, h), fill)
        draw = ImageDraw.Draw(image)
        border = tuple(int(c * 0.6 + b * 0.4) for c, b in zip(color, bg))
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=h * 0.3, outline=border, width=ss)
        cx, cy = int(F * 0.3) * ss, h // 2
        r = int(F * 0.11) * ss
        if kind == "ok":
            draw.line([(cx - r, cy), (cx - r * 0.3, cy + r * 0.8), (cx + r, cy - r * 0.8)], fill=color, width=ss * 2)
        elif kind == "warn":
            draw.polygon([(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)], fill=color)
        elif kind == "err":
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=ss * 2)
        else:
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
        small = fonts.load("ui_bold", F * 0.34 * ss)
        draw.text((icon_w + int(F * 0.18) * ss, h // 2), text, font=small, fill=color, anchor="lm")
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=h * 0.3, fill=255)
        image = image.resize((w // ss, h // ss), Image.LANCZOS)
        mask = mask.resize((w // ss, h // ss), Image.LANCZOS)
        rgb_f = np.asarray(image, dtype=np.float32)
        a_f = np.asarray(mask, dtype=np.float32) / 255.0
        patch = premultiplied(rgb_f * a_f[..., None], a_f)
        self.badges[key] = patch
        return patch

    def draw_badge(self, canvas, ox, oy, line, layer, t, gain):
        if not line.badge:
            return
        t_app = float(line.badge.get("t", line.end_t + 0.15))
        a = float(smoothstep((t - t_app) / 0.3))
        if a <= 0.0:
            return
        lay = self.layout
        patch = self.badge_patch(line)
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        baseline = sy + lay.baseline_local()
        x = sx + layer.x_text + len(line.code) * lay.adv + lay.F * 0.55 + (1.0 - a) * lay.F * 0.3
        y = baseline - lay.F * 0.5 - patch.shape[0] / 2.0 + lay.F * 0.1
        over(canvas, patch, int(round(x - ox)), int(round(y - oy)), gain * a)

    def popup_patch(self, line):
        key = line.index
        if key in self.popups:
            return self.popups[key]
        spec = line.popup
        F = self.layout.F
        theme = self.theme["popup"]
        items = [str(i) for i in spec["items"]][:6]
        font = fonts.load("ui_regular", F * 0.36)
        row = int(F * 0.7)
        tw = max(int(font.getlength(i)) for i in items)
        w = tw + int(F * 1.7)
        h = row * len(items) + int(F * 0.2)
        image = Image.new("RGB", (w, h), rgb(theme["bg"]))
        draw = ImageDraw.Draw(image)
        sel = int(spec.get("select", 0))
        for k, name in enumerate(items):
            top = int(F * 0.1) + k * row
            if k == sel:
                draw.rectangle([int(F * 0.06), top, w - int(F * 0.06), top + row], fill=rgb(theme["select"]))
            icon = rgb(self.theme["tokens"]["function"] if k % 2 == 0 else self.theme["tokens"]["keyword"])
            draw.rounded_rectangle(
                [int(F * 0.22), top + row * 0.28, int(F * 0.22) + row * 0.44, top + row * 0.72],
                radius=F * 0.05,
                fill=icon,
            )
            draw.text(
                (int(F * 0.95), top + row / 2),
                name,
                font=font,
                fill=rgb(theme["text"]) if k == sel else rgb(theme["dim"]),
                anchor="lm",
            )
        draw.rectangle([0, 0, w - 1, h - 1], outline=rgb(theme["border"]), width=max(F // 60, 1))
        rgb_f = np.asarray(image, dtype=np.float32)
        patch = premultiplied(rgb_f, np.ones((h, w), dtype=np.float32))
        self.popups[key] = patch
        return patch

    def draw_popup(self, canvas, ox, oy, line, layer, t):
        if not line.popup:
            return
        spec = line.popup
        t0 = float(spec.get("t0", line.t0))
        t1 = float(spec.get("t1", line.end_t))
        fade = 0.16
        a = float(smoothstep((t - t0) / fade) * (1.0 - smoothstep((t - (t1 - fade)) / fade)))
        if a <= 0.0:
            return
        lay = self.layout
        patch = self.popup_patch(line)
        sx, sy = lay.strip_origin(line.index, layer.base.shape[1])
        at = int(spec.get("at", len(line.code)))
        x = sx + layer.x_text + at * lay.adv
        y = sy + lay.strip_h * 0.5 + lay.F * 0.78 + (1.0 - a) * -lay.F * 0.2
        over(canvas, patch, int(round(x - ox)), int(round(y - oy)), a)

    def build_term_bg(self):
        lay = self.layout
        F = lay.F
        theme = self.theme["terminal"]
        w = lay.plate_w - lay.sidebar_w
        h = lay.term_h
        image = Image.new("RGB", (w, h), rgb(theme["bg"]))
        draw = ImageDraw.Draw(image)
        line = rgb(self.theme["chrome_line"])
        draw.line([0, 0, w, 0], fill=line, width=max(F // 50, 1))
        font = fonts.load("ui_regular", F * 0.3)
        title = self.tl.terminal.title
        x = F * 0.6
        for name in ("PROBLEMS", "OUTPUT", "DEBUG CONSOLE", title):
            active = name == title
            color = rgb(self.theme["chrome_text_active"] if active else self.theme["chrome_text"])
            draw.text((x, lay.term_head_h / 2), name, font=font, fill=color, anchor="lm")
            width = font.getlength(name)
            if active:
                draw.line(
                    [x, lay.term_head_h - F * 0.1, x + width, lay.term_head_h - F * 0.1],
                    fill=rgb(self.theme["tokens"]["keyword"]),
                    width=max(F // 40, 2),
                )
            x += width + F * 0.7
        rgb_f = np.asarray(image, dtype=np.float32)
        return premultiplied(rgb_f, np.full((h, w), 0.94, dtype=np.float32))

    def draw_terminal(self, canvas, ox, oy, t):
        term = self.tl.terminal
        if term is None:
            return
        lay = self.layout
        a = float(smoothstep((t - term.t) / 0.55))
        if a <= 0.0:
            return
        over(canvas, self.term_bg, lay.sidebar_w - ox, lay.term_top - oy, a)
        for j, layer in enumerate(self.plate.term_layers):
            ln = layer.line
            if t < ln.t0:
                continue
            full, started = ln.counts(t, 0.0)
            clip = int(layer.x_text + full * layer.adv) + 2
            sx, sy = lay.term_origin(j)
            over(canvas, layer.base[:, :clip], sx - ox, sy - oy, a)

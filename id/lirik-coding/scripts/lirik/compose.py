import math

import cv2
import numpy as np

from .blend import over, smoothstep
from .camera import CameraRig, IDX
from .effects import Effects
from .geometry import apply, local_scale, visible_box
from .lens import Lens
from .plate import Plate, token_color
from .theme import rgb


class Renderer:
    def __init__(self, cfg, tl, theme, analysis):
        self.cfg = cfg
        self.tl = tl
        self.theme = theme
        self.analysis = analysis
        self.plate = Plate(cfg, tl, theme)
        self.layout = self.plate.layout
        self.fx = Effects(cfg, tl, self.plate, analysis)
        self.rig = CameraRig(cfg, tl, self.layout, analysis)
        self.lens = Lens(cfg, tl.duration)
        self.bg = tuple(int(c) for c in theme["bg"])
        self.dt = 1.0 / cfg.fps

    def sample_times(self, t, state):
        cfg = self.cfg
        if cfg.motion_samples <= 1 or cfg.shutter <= 0.0:
            return [t], (0.0, 0.0)
        half = cfg.shutter * self.dt * 0.5
        lay = self.layout
        ha, _ = self.rig.matrix(t - half)
        hb, _ = self.rig.matrix(t + half)
        cx, cy = state[0], state[1]
        span = lay.F * 3.0
        pts = [(cx, cy), (cx - span, cy), (cx + span, cy), (cx, cy - span), (cx, cy + span)]
        moved = apply(hb, pts) - apply(ha, pts)
        shift = float(np.abs(moved).max())
        scale = cfg.width / 1080.0
        count = int(min(max(math.ceil(shift / (3.0 * scale)), 1), cfg.motion_samples))
        if count <= 1:
            return [t], (0.0, 0.0)
        vec = (float(moved[0, 0]), float(moved[0, 1]))
        return list(np.linspace(t - half, t + half, count)), vec

    def smear(self, image, vec, count):
        length = math.hypot(vec[0], vec[1]) / max(count - 1, 1)
        if length < 1.4 * self.cfg.width / 1080.0:
            return image
        size = int(min(max(round(length), 3), 41)) | 1
        kernel = np.zeros((size, size), dtype=np.float32)
        c = size // 2
        ux, uy = vec[0] / (math.hypot(vec[0], vec[1]) + 1e-9), vec[1] / (math.hypot(vec[0], vec[1]) + 1e-9)
        cv2.line(
            kernel,
            (int(round(c - ux * c)), int(round(c - uy * c))),
            (int(round(c + ux * c)), int(round(c + uy * c))),
            1.0,
            1,
        )
        kernel /= max(float(kernel.sum()), 1e-6)
        return cv2.filter2D(image, -1, kernel, borderType=cv2.BORDER_REPLICATE)

    def roi_for(self, times):
        lay = self.layout
        cfg = self.cfg
        picks = [times[0], times[len(times) // 2], times[-1]]
        boxes = [
            visible_box(self.rig.matrix(ts)[0], cfg.width, cfg.height, 0.06, lay.plate_w, lay.plate_h)
            for ts in picks
        ]
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes)
        y1 = max(b[3] for b in boxes)
        return x0, y0, x1, y1

    def line_sigma(self, d, dofk, layer):
        cfg = self.cfg
        scale = self.layout.F / 120.0
        ramp = float(smoothstep(d / 0.45))
        sigma = cfg.dof * dofk * scale * 6.2 * min(d, 3.4) ** 0.95 * ramp
        return min(sigma, layer.sigmas[-1])

    def line_gain(self, d, lock):
        near = 1.0 - (1.0 - 0.41) * float(smoothstep(d / 0.9))
        far = 1.0 - 0.3 * float(smoothstep((d - 1.5) / 2.0))
        return 1.0 + (near * far - 1.0) * lock

    def draw_plate(self, t, roi, state):
        cfg = self.cfg
        tl = self.tl
        lay = self.layout
        fx = self.fx
        x0, y0, x1, y1 = roi
        canvas = self.plate.base[y0:y1, x0:x1].copy()
        focus = float(state[IDX["focus"]])
        dofk = float(state[IDX["dofk"]])
        lock = float(state[IDX["lock"]])
        energy = self.analysis.energy_at(t)
        pulse = max(1.0 + cfg.pulse * (energy - 0.5) * 2.0, 0.3)
        active = tl.active_index(t)
        first_t = tl.lines[0].t0
        appear = float(smoothstep((t - (first_t - 0.25)) / 0.35))
        fx.draw_band(canvas, x0, y0, focus, appear)
        line = tl.lines[active]
        layer = self.plate.layers[active]
        full, started = line.counts(t, cfg.char_fade)
        token = None
        if t >= line.t0 and started > 0:
            k_last = started - 1
            soft = 1.0
            if line.code[k_last] == " " and k_last > 0:
                k_last -= 1
                soft = 0.6
            if line.tok_start.get(k_last) is not None:
                s = line.tok_start[k_last]
                e = min(line.tok_end[k_last], started)
                since_end = max(t - line.end_t, 0.0)
                strength = soft * (1.0 - float(smoothstep(since_end / 0.7)))
                token = (s, e, token_color(self.theme, line.types[k_last]), strength)
        if token is not None:
            fx.draw_word_pill(canvas, x0, y0, line, layer, token[0], token[1], token[2], token[3], appear)
        sx_a, sy_a = lay.strip_origin(active, layer.base.shape[1])
        if t >= line.t0:
            x_clip = int(layer.x_text + full * layer.adv) + 2
            fx.draw_reflection(canvas, x0, y0, layer, active, min(x_clip, layer.base.shape[1]), dofk * 0.9)
        for i in range(0, active + 1):
            ln = tl.lines[i]
            if t < ln.t0:
                continue
            lyr = self.plate.layers[i]
            sx, sy = lay.strip_origin(i, lyr.base.shape[1])
            if sx > x1 or sx + lyr.base.shape[1] < x0 or sy > y1 or sy + lyr.base.shape[0] < y0:
                continue
            d = abs(i - focus)
            sigma = self.line_sigma(d, dofk, lyr)
            gain = self.line_gain(d, lock)
            f_i, s_i = ln.counts(t, cfg.char_fade)
            data = lyr.at_sigma(sigma)
            if f_i < len(ln.code):
                clip = int(lyr.x_text + f_i * lyr.adv) + 2
                data = data[:, :clip]
            over(canvas, data, sx - x0, sy - y0, gain)
            fx.draw_squiggles(canvas, x0, y0, ln, lyr, t, gain)
            fx.draw_badge(canvas, x0, y0, ln, lyr, t, gain)
        if t >= line.t0:
            fx.draw_pop_chars(canvas, x0, y0, line, layer, full, started, t)
        if token is not None:
            fx.draw_word_glow(canvas, x0, y0, line, layer, token[0], token[1], token[2], token[3], 0.9 * pulse)
        self.draw_cursor(canvas, x0, y0, line, layer, full, started, t, pulse, appear)
        fx.draw_popup(canvas, x0, y0, line, layer, t)
        fx.draw_particles(canvas, x0, y0, t)
        fx.draw_terminal(canvas, x0, y0, t)
        reveal = float(smoothstep((0.65 - lock) / 0.5))
        if reveal > 0.0:
            over(canvas, self.plate.status, -x0, lay.status_y - y0, reveal)
        return canvas

    def cursor_position(self, line, full, started, t):
        cfg = self.cfg
        pos = float(full)
        if started > full:
            k = started - 1
            p = min(max((t - line.char_t[k]) / max(cfg.char_fade, 1e-3), 0.0), 1.0)
            pos = k + float(smoothstep(p))
        if t >= line.t0:
            pos = max(pos, float(line.indent))
        return pos

    def draw_cursor(self, canvas, ox, oy, line, layer, full, started, t, pulse, appear):
        tl = self.tl
        if t < tl.lines[0].t0 - 0.4:
            return
        pos = self.cursor_position(line, full, started, t)
        last_t = line.char_t[started - 1] if started > 0 else line.t0
        last_t = max(last_t, line.t0)
        idle = t - last_t
        nxt = line.char_t[started] if started < len(line.code) else None
        busy = nxt is not None and nxt - t < 0.14
        if idle < 0.35 or busy:
            visible = 1.0
        else:
            visible = 0.5 + 0.5 * math.cos(2.0 * math.pi * 1.1 * (idle - 0.35))
            visible = 0.15 + 0.85 * visible
        k = min(max(started - 1, 0), len(line.code) - 1)
        color = token_color(self.theme, line.types[k]) if started > 0 and line.code[k] != " " else np.asarray(
            rgb(self.theme["cursor"]), dtype=np.float32
        )
        self.fx.draw_cursor(canvas, ox, oy, line, layer, pos, color, visible * appear, pulse)

    def warp(self, canvas, times, roi, state):
        cfg = self.cfg
        x0, y0 = roi[0], roi[1]
        mats = [self.rig.matrix(ts)[0] for ts in times]
        shift = np.array([[1.0, 0.0, x0], [0.0, 1.0, y0], [0.0, 0.0, 1.0]])
        mid = mats[len(mats) // 2]
        scale = local_scale(mid, state[0], state[1])
        src = canvas
        levels = 0
        while scale < 0.55 and levels < 3 and min(src.shape[:2]) > 64:
            src = cv2.pyrDown(src)
            scale *= 2.0
            levels += 1
        up = np.diag([2.0 ** levels, 2.0 ** levels, 1.0])
        interp = cv2.INTER_CUBIC if (len(mats) == 1 and scale > 1.03) else cv2.INTER_LINEAR
        acc = None
        for k, h in enumerate(mats):
            out = cv2.warpPerspective(
                src,
                h @ shift @ up,
                (cfg.width, cfg.height),
                flags=interp,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=self.bg,
            )
            if acc is None:
                acc = out.astype(np.float32)
            else:
                acc += (out.astype(np.float32) - acc) / (k + 1)
        return acc

    def frame(self, t, index):
        cfg = self.cfg
        _, state = self.rig.matrix(t)
        times, vec = self.sample_times(t, state)
        roi = self.roi_for(times)
        canvas = self.draw_plate(t, roi, state)
        image = self.warp(canvas, times, roi, state)
        if len(times) > 1:
            image = self.smear(image, vec, len(times))
        energy = self.analysis.energy_at(t)
        return self.lens.process(image, state, t, energy, index), state, len(times)

    def cursor_screen(self, t):
        h, state = self.rig.matrix(t)
        tl = self.tl
        lay = self.layout
        idx = tl.active_index(t)
        line = tl.lines[idx]
        full, started = line.counts(t, self.cfg.char_fade)
        pos = self.cursor_position(line, full, started, t)
        point = apply(h, [(lay.text_x0 + pos * lay.adv, lay.line_center(idx))])[0]
        scale = local_scale(h, lay.text_x0 + pos * lay.adv, lay.line_center(idx))
        return point, scale, state

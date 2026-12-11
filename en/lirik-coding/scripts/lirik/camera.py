import math

import numpy as np

from .geometry import homography

IDX = {
    "x": 0,
    "y": 1,
    "logz": 2,
    "roll": 3,
    "yaw": 4,
    "pitch": 5,
    "lock": 6,
    "off_x": 7,
    "off_y": 8,
    "focus": 9,
    "dofk": 10,
}
WIDTH = 11
SMOOTH_KEYS = ("x", "y", "logz", "roll", "yaw", "pitch")


def bump(u, rise, fall):
    if u < 0.0:
        return 0.0
    if u < rise:
        return 1.0
    v = min((u - rise) / max(fall - rise, 1e-6), 1.0)
    return 0.5 * (1.0 + math.cos(math.pi * v))


class CameraRig:
    def __init__(self, cfg, tl, layout, analysis):
        self.cfg = cfg
        self.tl = tl
        self.layout = layout
        self.analysis = analysis
        self.dt = 1.0 / cfg.sim_hz
        self.z_macro = cfg.width / (cfg.macro_chars * layout.adv)
        self.pull = self.pull_target()
        self.trig = self.build_triggers()
        self.path = self.simulate()

    def pull_target(self):
        lay = self.layout
        cfg = self.cfg
        x0 = lay.text_x0 - lay.num_w - lay.F * 0.4
        x1 = lay.text_x0 + (lay.max_cols + 1.5) * lay.adv
        y0 = lay.code_top - lay.F * 0.4
        y1 = lay.content_bottom + lay.F * 0.3 + lay.status_h
        w = x1 - x0
        h = y1 - y0
        z = min(0.94 * cfg.width / w, 0.9 * cfg.height / h, self.z_macro)
        return (x0 + w / 2.0, y0 + h / 2.0, z)

    def build_triggers(self):
        lines = self.tl.lines
        trig = np.zeros(len(lines))
        trig[0] = lines[0].t0 - self.cfg.lead_max
        for i in range(1, len(lines)):
            trig[i] = min(max(lines[i - 1].end_t + 0.04, lines[i].t0 - self.cfg.lead_max), lines[i].t0)
            trig[i] = max(trig[i], trig[i - 1] + 1e-3)
        return trig

    def lead_index(self, t):
        idx = int(np.searchsorted(self.trig, t, side="right")) - 1
        return max(idx, 0)

    def targets(self, t):
        cfg = self.cfg
        tl = self.tl
        lay = self.layout
        energy = self.analysis.energy_at(t)
        sway_r = math.sin(2 * math.pi * t / 7.3) * 0.55 * cfg.sway
        sway_y = math.sin(2 * math.pi * t / 9.1 + 1.3) * 0.8 * cfg.sway
        sway_p = math.sin(2 * math.pi * t / 11.0 + 0.4) * 0.4 * cfg.sway
        idx = self.lead_index(t)
        line = tl.lines[idx]
        side = 1.0 if idx % 2 == 0 else -1.0
        if t >= tl.pull_t:
            px, py, pz = self.pull
            return {
                "x": px,
                "y": py,
                "logz": math.log(pz),
                "roll": math.radians(side * cfg.roll_deg * 0.3 * (0.8 + 0.2 * energy) + sway_r * 0.5),
                "yaw": math.radians(-side * cfg.yaw_deg * 0.35 + sway_y * 0.5),
                "pitch": math.radians(cfg.pitch_deg * 0.5 + sway_p * 0.5),
                "lock": 0.0,
                "omega_pos": cfg.pull_omega,
                "omega_zoom": cfg.pull_omega,
                "omega_rot": cfg.pull_omega,
                "omega_lock": cfg.pull_omega * 1.2,
                "focus": float(len(tl.lines) - 1),
            }
        c = line.chars_float(t + cfg.lead)
        x = lay.text_x0 + c * lay.adv
        y = lay.line_center(idx)
        vis = min(max(cfg.grow * c + 5.0, cfg.macro_chars), cfg.wide_chars)
        zoom = cfg.macro_chars / vis
        u = t - self.trig[idx]
        dip = math.exp(-(((u - 0.18) / 0.32) ** 2)) if u >= 0.0 else 0.0
        zoom *= 1.0 - cfg.breath * dip
        for cue in tl.camera_cues:
            if cue.get("t0", -1e9) <= t <= cue.get("t1", 1e9) and "zoom" in cue:
                zoom *= float(cue["zoom"])
        whip = bump(u, 0.12, cfg.whip_time) if u < cfg.whip_time + 0.12 else 0.0
        omega = cfg.pan_omega + (cfg.whip_omega - cfg.pan_omega) * whip
        return {
            "x": x,
            "y": y,
            "logz": math.log(max(zoom, 1e-3) * self.z_macro),
            "roll": math.radians(side * cfg.roll_deg * (0.75 + 0.25 * energy) + sway_r),
            "yaw": math.radians(-side * cfg.yaw_deg * (0.8 + 0.2 * energy) + sway_y),
            "pitch": math.radians(cfg.pitch_deg + sway_p),
            "lock": 1.0,
            "omega_pos": omega,
            "omega_zoom": cfg.zoom_omega,
            "omega_rot": cfg.rot_omega,
            "omega_lock": 3.0,
            "focus": float(tl.active_index(t + 0.04)),
        }

    def simulate(self):
        cfg = self.cfg
        tl = self.tl
        steps = int(math.ceil((tl.duration + 1.0) / self.dt)) + 1
        path = np.zeros((steps, WIDTH))
        first = self.targets(0.0)
        main = {k: first[k] for k in SMOOTH_KEYS}
        pre = dict(main)
        main["lock"] = 1.0
        main["focus"] = 0.0
        main_v = {k: 0.0 for k in main}
        pre_v = {k: 0.0 for k in SMOOTH_KEYS}
        omega_pre = cfg.pre_omega
        off_x = (cfg.cursor_x - 0.5) * cfg.width
        off_y = (cfg.cursor_y - 0.5) * cfg.height
        dt = self.dt
        for n in range(steps):
            t = n * dt
            goal = self.targets(t)
            for key in SMOOTH_KEYS:
                acc = omega_pre * omega_pre * (goal[key] - pre[key]) - 2.0 * omega_pre * pre_v[key]
                pre_v[key] += acc * dt
                pre[key] += pre_v[key] * dt
            plan = (
                ("x", "omega_pos", cfg.damping, pre["x"]),
                ("y", "omega_pos", cfg.damping, pre["y"]),
                ("logz", "omega_zoom", cfg.damping, pre["logz"]),
                ("roll", "omega_rot", 1.0, pre["roll"]),
                ("yaw", "omega_rot", 1.0, pre["yaw"]),
                ("pitch", "omega_rot", 1.0, pre["pitch"]),
                ("lock", "omega_lock", 1.0, goal["lock"]),
                ("focus", None, 1.0, goal["focus"]),
            )
            for key, omega_key, damp, target in plan:
                omega = goal[omega_key] if omega_key else 13.0
                acc = omega * omega * (target - main[key]) - 2.0 * damp * omega * main_v[key]
                main_v[key] += acc * dt
                main[key] += main_v[key] * dt
            lock = min(max(main["lock"], 0.0), 1.0)
            path[n] = (
                main["x"],
                main["y"],
                main["logz"],
                main["roll"],
                main["yaw"],
                main["pitch"],
                lock,
                off_x,
                off_y,
                main["focus"],
                0.12 + 0.88 * lock,
            )
        return path

    def sample(self, t):
        pos = min(max(t, 0.0) / self.dt, len(self.path) - 1.001)
        i = int(pos)
        f = pos - i
        return self.path[i] * (1.0 - f) + self.path[i + 1] * f

    def matrix(self, t):
        state = self.sample(t)
        cfg = self.cfg
        return homography(state[:9], cfg.width, cfg.height, cfg.focal), state

    def metrics(self):
        stride = max(int(round(self.cfg.sim_hz / self.cfg.fps)), 1)
        pos = self.path[::stride, :2]
        dt = stride * self.dt
        vel = np.diff(pos, axis=0) / dt
        acc = np.diff(vel, axis=0) / dt
        jerk = np.diff(acc, axis=0) / dt
        scale = self.layout.F
        return {
            "speed_p99_F_per_s": float(np.percentile(np.hypot(vel[:, 0], vel[:, 1]), 99) / scale),
            "accel_p99_F_per_s2": float(np.percentile(np.hypot(acc[:, 0], acc[:, 1]), 99) / scale),
            "jerk_rms_F_per_s3": float(np.sqrt(np.mean(jerk ** 2)) / scale),
        }

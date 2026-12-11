import argparse
import json
import sys

import numpy as np

from lirik.camera import CameraRig
from lirik.config import PRESETS, load_json, make_config
from lirik.plate import Layout
from lirik.score import Analysis, Timeline
from lirik.theme import load_theme


def legacy_path(cfg, tl, layout, inertia):
    frames = int(tl.duration * cfg.fps) + 1
    cam = np.zeros(2)
    out = np.zeros((frames, 2))
    for n in range(frames):
        t = n / cfg.fps
        idx = tl.active_index(t)
        c = tl.lines[idx].chars_float(t)
        target = np.array([layout.text_x0 + c * layout.adv, layout.line_center(idx)])
        if n == 0:
            cam = target.copy()
        cam = cam * inertia + target * (1.0 - inertia)
        out[n] = cam
    return out


def path_metrics(pos, fps, scale):
    vel = np.diff(pos, axis=0) * fps
    acc = np.diff(vel, axis=0) * fps
    jerk = np.diff(acc, axis=0) * fps
    return {
        "speed_p99_F_per_s": float(np.percentile(np.hypot(vel[:, 0], vel[:, 1]), 99) / scale),
        "accel_p99_F_per_s2": float(np.percentile(np.hypot(acc[:, 0], acc[:, 1]), 99) / scale),
        "jerk_rms_F_per_s3": float(np.sqrt(np.mean(jerk ** 2)) / scale),
    }


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--score", required=True)
    p.add_argument("--preset", default="final", choices=sorted(PRESETS))
    p.add_argument("--inertia", type=float, default=0.89)
    p.add_argument("--set", dest="overrides", action="append", default=[])
    args = p.parse_args(argv)
    cfg = make_config(args.preset, args.overrides)
    tl = Timeline(load_json(args.score), cfg)
    layout = Layout(cfg, tl, load_theme())
    rig = CameraRig(cfg, tl, layout, Analysis())
    spring = path_metrics(rig.path[:: max(cfg.sim_hz // cfg.fps, 1), :2], cfg.fps, layout.F)
    legacy = path_metrics(legacy_path(cfg, tl, layout, args.inertia), cfg.fps, layout.F)
    ratio = {k: legacy[k] / max(spring[k], 1e-9) for k in spring}
    print(json.dumps({"spring": spring, "legacy_ema": legacy, "legacy_over_spring": ratio}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

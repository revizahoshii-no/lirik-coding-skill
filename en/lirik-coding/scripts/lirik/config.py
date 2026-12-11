import json
from dataclasses import dataclass, fields


@dataclass
class RenderConfig:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    crf: int = 20
    x264_preset: str = "medium"
    motion_samples: int = 9
    shutter: float = 0.5
    macro_chars: float = 15.0
    wide_chars: float = 44.0
    grow: float = 0.7
    cursor_x: float = 0.60
    cursor_y: float = 0.52
    roll_deg: float = 4.5
    yaw_deg: float = 7.0
    pitch_deg: float = 2.0
    focal: float = 1.15
    pan_omega: float = 6.0
    whip_omega: float = 9.0
    whip_time: float = 0.38
    zoom_omega: float = 3.4
    rot_omega: float = 3.0
    pull_omega: float = 2.1
    pre_omega: float = 18.0
    lead: float = 0.26
    lead_max: float = 0.6
    damping: float = 0.92
    breath: float = 0.16
    dof: float = 1.0
    bloom: float = 0.55
    vignette: float = 0.35
    grain: float = 0.003
    fade_in: float = 0.6
    fade_out: float = 1.0
    pop_scale: float = 1.55
    char_fade: float = 0.075
    typing_jitter: float = 0.16
    particles: float = 1.0
    pulse: float = 0.35
    sway: float = 1.0
    seed: int = 7
    qc_frames: int = 16
    sim_hz: int = 240


PRESETS = {
    "draft": {
        "width": 540,
        "height": 960,
        "fps": 24,
        "crf": 27,
        "x264_preset": "veryfast",
        "motion_samples": 5,
    },
    "final": {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "crf": 20,
        "x264_preset": "medium",
        "motion_samples": 9,
    },
}


def make_config(preset, pairs):
    if preset not in PRESETS:
        raise ValueError(preset)
    cfg = RenderConfig(**PRESETS[preset])
    kinds = {f.name: f.type for f in fields(RenderConfig)}
    for pair in pairs or []:
        if "=" not in pair:
            raise ValueError(pair)
        key, raw = pair.split("=", 1)
        key = key.strip()
        if key not in kinds:
            raise KeyError(key)
        kind = kinds[key]
        value = kind(raw) if kind in (int, float, str) else raw
        setattr(cfg, key, value)
    return cfg


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)

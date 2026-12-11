import shutil
import subprocess

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d, uniform_filter1d

RATE = 22050
VOCAL_LOW = 350.0
VOCAL_HIGH = 3200.0
SIDE_WEIGHT = 0.5


class AudioError(Exception):
    def __init__(self, kind, detail=""):
        super().__init__(kind + (": " + detail if detail else ""))
        self.kind = kind
        self.detail = detail


def decode(path, start=0.0, length=None):
    if not shutil.which("ffmpeg"):
        raise AudioError("no_ffmpeg")
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % max(start, 0.0)]
    if length:
        cmd += ["-t", "%.3f" % length]
    cmd += ["-i", path, "-vn", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"]
    run = subprocess.run(cmd, capture_output=True)
    if run.returncode != 0 or not run.stdout:
        raise AudioError("decode", run.stderr.decode("utf-8", "replace").strip())
    data = np.frombuffer(run.stdout, dtype=np.float32)
    data = data[: len(data) // 2 * 2].reshape(-1, 2)
    if len(data) < RATE:
        raise AudioError("short")
    return data.astype(np.float64)


def band(x, low, high):
    sos = signal.butter(4, [low, high], btype="band", fs=RATE, output="sos")
    return signal.sosfiltfilt(sos, x)


def rms_track(x, hop, win):
    hop_n = max(int(round(hop * RATE)), 1)
    win_n = max(int(round(win * RATE)), 2)
    pad = np.concatenate([np.zeros(win_n // 2), x, np.zeros(win_n)])
    acc = np.concatenate([[0.0], np.cumsum(pad * pad)])
    frames = len(x) // hop_n + 1
    starts = np.arange(frames) * hop_n
    ends = np.minimum(starts + win_n, len(pad))
    return np.sqrt(np.maximum(acc[ends] - acc[starts], 0.0) / win_n)


def normalise(v, percentile=98.0):
    top = float(np.percentile(v, percentile))
    if top <= 1e-9:
        return np.zeros_like(v)
    return np.clip(v / top, 0.0, 1.0)


def pick_onsets(vocal, hop):
    rise = np.maximum(np.diff(vocal, prepend=vocal[0]), 0.0)
    rise = gaussian_filter1d(rise, 1.0)
    top = float(rise.max())
    if top <= 1e-9:
        return []
    peaks, _ = signal.find_peaks(rise, height=0.25 * top, distance=max(int(0.12 / hop), 1))
    ahead = max(int(0.1 / hop), 1)
    keep = [int(p) for p in peaks if vocal[min(p + ahead, len(vocal) - 1)] > 0.15]
    return [round(p * hop, 3) for p in keep]


def find_phrases(vocal, hop, level=0.2, merge_gap=0.35, min_len=0.25):
    active = vocal > level
    edges = np.diff(np.concatenate([[0], active.astype(np.int8), [0]]))
    starts = np.flatnonzero(edges == 1)
    stops = np.flatnonzero(edges == -1)
    spans = [[s * hop, e * hop] for s, e in zip(starts, stops)]
    merged = []
    for span in spans:
        if merged and span[0] - merged[-1][1] < merge_gap:
            merged[-1][1] = span[1]
        else:
            merged.append(span)
    return [[round(a, 3), round(b, 3)] for a, b in merged if b - a >= min_len]


def find_climax(energy, hop, duration):
    size = max(int(1.5 / hop), 3)
    smooth = uniform_filter1d(energy, size=size, mode="nearest")
    floor = int(0.2 * len(smooth)) if duration > 8.0 else 0
    window = smooth[floor:]
    if len(window) == 0:
        return round(duration * 0.8, 3)
    return round((floor + int(np.argmax(window))) * hop, 3)


def analyze(stereo, hop=0.02, start=0.0):
    mid = (stereo[:, 0] + stereo[:, 1]) / 2.0
    side = (stereo[:, 0] - stereo[:, 1]) / 2.0
    voice = rms_track(band(mid, VOCAL_LOW, VOCAL_HIGH), hop, 0.05)
    spill = rms_track(band(side, VOCAL_LOW, VOCAL_HIGH), hop, 0.05)
    vocal = normalise(np.maximum(voice - SIDE_WEIGHT * spill, 0.0))
    energy = normalise(gaussian_filter1d(rms_track(mid, hop, 0.08), 4.0))
    vocal_smooth = gaussian_filter1d(vocal, 1.5)
    duration = len(stereo) / RATE
    return {
        "version": 2,
        "hop": hop,
        "audio_start": start,
        "duration": round(duration, 3),
        "energy": [round(float(x), 3) for x in energy],
        "vocal": [round(float(x), 3) for x in vocal],
        "onsets": pick_onsets(vocal_smooth, hop),
        "phrases": find_phrases(vocal_smooth, hop),
        "climax": {"t": find_climax(energy, hop, duration)},
    }

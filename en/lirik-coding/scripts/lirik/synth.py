import numpy as np
from scipy.io import wavfile

CODE = [
    "export function buildScene(input) {",
    "  if (input.size.isReady()",
    "    > compare(input, limit)) {",
    "    state.mode = active;",
    "    run(compute(input), \"label\");",
    "    return finish(state).total;",
    "  }",
    "}",
]


def synthetic_score(duration=18.0):
    lead = 0.9
    tail = 3.4
    slot = (duration - lead - tail) / len(CODE)
    lines = []
    for i, code in enumerate(CODE):
        t0 = lead + i * slot
        t1 = t0 + slot * 0.78
        line = {"code": code, "t0": round(t0, 3), "t1": round(t1, 3)}
        if i == 2:
            word = code.index("limit")
            line["anchors"] = [[word, round(t0 + (t1 - t0) * 0.7, 3)]]
            line["squiggles"] = [{"from": word, "to": word + 5, "severity": "warning"}]
        if i == 3:
            line["badge"] = {"text": "ready", "kind": "ok"}
        if i == 1:
            line["popup"] = {
                "at": code.index("isReady"),
                "items": ["isReady", "isEmpty", "isValid"],
                "t0": round(t0 + (t1 - t0) * 0.55, 3),
                "t1": round(t1 + 0.4, 3),
            }
        lines.append(line)
    term_t = lead + len(CODE) * slot + 0.6
    return {
        "meta": {"file": "scene.ts", "project": "selftest", "folder": "src", "title": "SELFTEST"},
        "duration": duration,
        "lines": lines,
        "terminal": {
            "t": round(term_t, 3),
            "entries": [
                {"text": "$ tsc --noEmit", "kind": "cmd"},
                {"text": "compiled in 0.4s", "kind": "ok"},
                {"text": "0 errors, 1 warning", "kind": "warn"},
            ],
        },
    }


def synthetic_wav(path, duration=18.0, rate=44100):
    n = int(duration * rate)
    t = np.arange(n) / rate
    syll = np.clip(np.sin(2 * np.pi * 3.6 * t), 0, None) ** 1.4
    voice = (
        np.sin(2 * np.pi * 440 * t) * 0.5
        + np.sin(2 * np.pi * 880 * t) * 0.25
        + np.sin(2 * np.pi * 1320 * t) * 0.12
    ) * syll
    gate = (t > 0.9) & (t < duration - 3.2)
    voice = voice * gate
    kick = np.sin(2 * np.pi * 55 * t) * np.exp(-((t * 2.0) % 1.0) * 9.0)
    pad_l = np.sin(2 * np.pi * 330 * t + 0.3) * 0.18
    pad_r = np.sin(2 * np.pi * 330 * t + 2.2) * 0.18
    swell = np.clip((t - (duration - 4.2)) / 1.4, 0.0, 1.0)
    left = (voice * 0.5 + kick * 0.5 + pad_l + swell * 0.3 * np.sin(2 * np.pi * 110 * t)) * 0.8
    right = (voice * 0.5 + kick * 0.5 + pad_r + swell * 0.3 * np.sin(2 * np.pi * 110 * t)) * 0.8
    stereo = np.stack([left, right], axis=1)
    peak = max(float(np.abs(stereo).max()), 1e-6)
    wavfile.write(path, rate, (stereo / peak * 0.8 * 32767).astype(np.int16))
    return path

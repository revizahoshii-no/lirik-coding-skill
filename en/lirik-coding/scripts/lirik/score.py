import numpy as np

from .config import load_json
from .lex import char_types, highlight, token_bounds
from .messages import msg

POP_TYPES = frozenset(
    ["keyword", "function", "property", "variable", "param", "string", "number", "constant", "value", "comment"]
)
PUNCT_WEIGHT = frozenset(".,;:()[]{}\"'`")


class ScoreError(Exception):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


def char_weights(code, start, stop):
    out = np.ones(stop - start)
    for k in range(start, stop):
        ch = code[k]
        if ch == " ":
            out[k - start] = 0.5
        elif ch in PUNCT_WEIGHT:
            out[k - start] = 0.75
    return out


def assign_char_times(code, t0, t1, anchors, jitter, seed):
    n = len(code)
    lead = n - len(code.lstrip(" "))
    knots = [(0, t0), (lead, t0)]
    for c, t in sorted((int(a[0]), float(a[1])) for a in anchors):
        if c < lead or c >= n:
            continue
        if c == knots[-1][0]:
            knots[-1] = (c, max(t, knots[-1][1]))
        elif c > knots[-1][0]:
            knots.append((c, max(t, knots[-1][1])))
    end_t = max(t1, knots[-1][1])
    knots.append((n, end_t))
    times = np.full(n, t0, dtype=np.float64)
    noise = np.random.default_rng(seed).uniform(-1.0, 1.0, max(n, 1))
    for (ca, ta), (cb, tb) in zip(knots[:-1], knots[1:]):
        if cb <= ca:
            continue
        w = char_weights(code, ca, cb) * (1.0 + jitter * noise[ca:cb])
        cum = np.concatenate([[0.0], np.cumsum(w)])
        times[ca:cb] = ta + (tb - ta) * cum[:-1] / cum[-1]
    return times, end_t


class Line:
    def __init__(self, index, raw, spans, jitter, seed):
        self.index = index
        self.code = raw["code"].replace("\t", "  ")
        self.t0 = float(raw["t0"])
        self.t1 = float(raw["t1"])
        self.lyric = raw.get("lyric", "")
        self.indent = len(self.code) - len(self.code.lstrip(" "))
        self.char_t, self.end_t = assign_char_times(
            self.code, self.t0, self.t1, raw.get("anchors", []), jitter, seed * 1009 + index
        )
        self.spans = spans
        self.types = char_types(self.code, spans, raw.get("types"))
        self.tok_start, self.tok_end = token_bounds(self.types, self.code)
        self.squiggles = list(raw.get("squiggles", []))
        self.badge = raw.get("badge")
        self.popup = raw.get("popup")
        self.kind = "code"
        xp = np.append(self.char_t, self.end_t) + np.arange(len(self.code) + 1) * 1e-7
        self.xp = xp
        self.fp = np.arange(len(self.code) + 1, dtype=np.float64)

    def chars_float(self, t):
        return float(np.interp(t, self.xp, self.fp))

    def counts(self, t, fade):
        full = int(np.searchsorted(self.char_t, t - fade, side="right"))
        started = int(np.searchsorted(self.char_t, t, side="right"))
        return full, started

    def is_pop_start(self, k):
        return (
            self.types[k] in POP_TYPES
            and self.tok_start.get(k) == k
            and self.code[k] != " "
        )


class TermLine(Line):
    def __init__(self, index, text, kind, t0, t1, jitter, seed):
        raw = {"code": text, "t0": t0, "t1": t1}
        super().__init__(index, raw, [], jitter, seed)
        self.kind = kind


class Terminal:
    def __init__(self, raw, jitter, seed):
        self.t = float(raw["t"])
        self.title = raw.get("title", "TERMINAL")
        cps = float(raw.get("cps", 26.0))
        out_cps = float(raw.get("out_cps", 150.0))
        gap = float(raw.get("gap", 0.22))
        cursor = self.t + 0.35
        self.lines = []
        for j, entry in enumerate(raw["entries"]):
            text = entry["text"]
            kind = entry.get("kind", "dim")
            speed = cps if kind == "cmd" else out_cps
            start = float(entry["t"]) if "t" in entry else cursor
            end = start + max(len(text), 1) / speed
            self.lines.append(TermLine(j, text, kind, start, end, jitter if kind == "cmd" else 0.0, seed + 50 + j))
            cursor = end + gap
        self.end = cursor


class Timeline:
    def __init__(self, raw, cfg):
        problems = validate(raw)
        hard = [p for p in problems if p[0] == "E"]
        if hard:
            raise ScoreError([p[2:] for p in hard])
        self.meta = dict(raw.get("meta", {}))
        self.duration = float(raw["duration"])
        codes = [ln["code"].replace("\t", "  ") for ln in raw["lines"]]
        spans = highlight(codes)
        self.lines = [
            Line(i, ln, spans[i], cfg.typing_jitter, cfg.seed)
            for i, ln in enumerate(raw["lines"])
        ]
        self.starts = np.array([ln.t0 for ln in self.lines])
        self.terminal = (
            Terminal(raw["terminal"], cfg.typing_jitter, cfg.seed) if raw.get("terminal") else None
        )
        self.pull_t = self.resolve_pull(raw)
        self.camera_cues = list(raw.get("camera", {}).get("cues", []))

    def resolve_pull(self, raw):
        climax = raw.get("climax", {})
        if "t" in climax:
            value = float(climax["t"])
        elif self.terminal is not None:
            value = self.terminal.t - 0.9
        else:
            value = self.lines[-1].t1 + 0.5
        return float(min(max(value, 0.0), self.duration - 0.8))

    def active_index(self, t):
        idx = int(np.searchsorted(self.starts, t, side="right")) - 1
        return max(idx, 0)


def validate(raw):
    out = []
    if not isinstance(raw, dict) or not raw.get("lines"):
        return ["E " + msg("score.no_lines")]
    if "duration" not in raw:
        out.append("E " + msg("score.no_duration"))
        return out
    duration = float(raw["duration"])
    prev_t1 = None
    depth = 0
    for i, ln in enumerate(raw["lines"]):
        for key in ("code", "t0", "t1"):
            if key not in ln:
                out.append("E " + msg("score.line_missing", line=i + 1, field=key))
        if "code" not in ln or "t0" not in ln or "t1" not in ln:
            continue
        code = ln["code"].replace("\t", "  ")
        t0, t1 = float(ln["t0"]), float(ln["t1"])
        if t1 <= t0:
            out.append("E " + msg("score.line_time_order", line=i + 1, t0=t0, t1=t1))
        if t1 > duration + 1e-6:
            out.append("E " + msg("score.beyond_duration", line=i + 1, t1=t1, duration=duration))
        if prev_t1 is not None and t0 < prev_t1 - 0.05:
            out.append("E " + msg("score.overlap", line=i + 1, prev=prev_t1, t0=t0))
        prev_t1 = t1
        last_c, last_t = -1, t0 - 1e-6
        for a in ln.get("anchors", []):
            c, t = int(a[0]), float(a[1])
            if c < 0 or c >= len(code):
                out.append("E " + msg("score.anchor_range", line=i + 1, c=c, n=len(code)))
            elif c <= last_c or t < last_t - 1e-6:
                out.append("E " + msg("score.anchor_order", line=i + 1, c=c))
            elif t < t0 - 1e-6 or t > t1 + 1e-6:
                out.append("E " + msg("score.anchor_window", line=i + 1, t=t, t0=t0, t1=t1))
            last_c, last_t = c, t
        typed = len(code.strip())
        if typed and (t1 - t0) > 0 and typed / (t1 - t0) > 30.0:
            out.append("W " + msg("score.cps_high", line=i + 1, cps=typed / (t1 - t0)))
        for ch in code:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
    if depth != 0:
        out.append("W " + msg("score.brackets", depth=depth))
    term = raw.get("terminal")
    if term:
        if "t" not in term or not term.get("entries"):
            out.append("E " + msg("score.terminal_shape"))
        elif float(term["t"]) > duration:
            out.append("E " + msg("score.terminal_late", t=term["t"], duration=duration))
    return out


def load_score(path):
    return load_json(path)


class Analysis:
    def __init__(self, raw=None):
        self.raw = raw or {}
        env = self.raw.get("energy")
        self.hop = float(self.raw.get("hop", 0.02))
        self.energy = np.asarray(env, dtype=np.float64) if env else None
        vocal = self.raw.get("vocal")
        self.vocal = np.asarray(vocal, dtype=np.float64) if vocal else None

    def energy_at(self, t):
        if self.energy is None or len(self.energy) < 2:
            return 0.5
        x = np.arange(len(self.energy)) * self.hop
        return float(np.interp(t, x, self.energy))

    def vocal_at(self, t):
        if self.vocal is None or len(self.vocal) < 2:
            return 0.5
        x = np.arange(len(self.vocal)) * self.hop
        return float(np.interp(t, x, self.vocal))

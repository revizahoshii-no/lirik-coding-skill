import math
import re

import numpy as np
from PIL import Image, ImageDraw

from . import fonts
from .blend import blur_rgba, premultiplied
from .glyphs import GlyphCache, stamp
from .theme import rgb

SIGMAS = (0.0, 1.6, 3.4, 5.8, 9.0, 13.5, 19.0)
SYMBOL = re.compile(r"function\s+([A-Za-z_$][\w$]*)")


class Layout:
    def __init__(self, cfg, tl, theme):
        probe = fonts.load("mono_bold", 100)
        ratio = probe.getlength("M") / 100.0
        self.F = int(round(cfg.width / (cfg.macro_chars * ratio)))
        F = self.F
        self.font = fonts.load("mono_bold", F)
        self.font_italic = fonts.load("mono_italic", F)
        self.font_num = fonts.load("mono_bold", F * 0.5)
        self.font_term = fonts.load("mono_bold", F * 0.72)
        self.adv = self.font.getlength("M")
        self.adv_num = self.font_num.getlength("M")
        self.adv_term = self.font_term.getlength("M")
        self.line_h = int(round(F * 1.62))
        self.strip_h = int(round(self.line_h * 1.5))
        self.margin = int(round(F * 0.5))
        self.num_w = int(round(F * 2.6))
        self.title_h = int(round(F * 0.62))
        self.tab_h = int(round(F * 0.78))
        self.crumb_h = int(round(F * 0.56))
        self.sidebar_w = int(round(F * 8.5))
        self.status_h = int(round(F * 0.62))
        self.text_x0 = self.sidebar_w + int(round(F * 0.4)) + self.num_w
        self.n_lines = len(tl.lines)
        term_lines = tl.terminal.lines if tl.terminal else []
        cols = [len(ln.code) for ln in tl.lines]
        self.max_cols = max(cols) if cols else 1
        term_cols = max([len(ln.code) * 0.72 for ln in term_lines], default=0)
        self.plate_w = int(
            self.text_x0 + math.ceil((max(self.max_cols, term_cols) + 3.0) * self.adv) + F * 3.5
        )
        self.code_top = self.title_h + self.tab_h + self.crumb_h + int(round(F * 0.8))
        self.code_bottom = self.code_top + self.n_lines * self.line_h
        self.term_line_h = int(round(F * 0.98))
        self.term_head_h = int(round(F * 0.8))
        if term_lines:
            self.term_top = self.code_bottom + int(round(F * 0.9))
            self.term_h = self.term_head_h + (len(term_lines) + 1) * self.term_line_h
            self.content_bottom = self.term_top + self.term_h
        else:
            self.term_top = self.code_bottom
            self.term_h = 0
            self.content_bottom = self.code_bottom + int(round(F * 0.4))
        self.plate_h = self.content_bottom + int(round(F * 0.3)) + self.status_h
        self.status_y = self.plate_h - self.status_h
        if self.plate_w > 16000 or self.plate_h > 16000:
            raise ValueError("plate")

    def line_top(self, i):
        return self.code_top + i * self.line_h

    def line_center(self, i):
        return self.line_top(i) + self.line_h * 0.5

    def text_x(self, c):
        return self.text_x0 + c * self.adv

    def strip_origin(self, i, layer_w):
        x = self.text_x0 - self.num_w - self.margin
        y = self.line_top(i) + self.line_h * 0.5 - self.strip_h * 0.5
        return int(round(x)), int(round(y))

    def baseline_local(self):
        return self.strip_h * 0.5 + self.F * 0.30

    def term_origin(self, j):
        x = self.text_x0 - self.num_w - self.margin
        y = self.term_top + self.term_head_h + j * self.term_line_h + self.term_line_h * 0.5 - self.strip_h * 0.5
        return int(round(x)), int(round(y))


def symbol_of(tl):
    for ln in tl.lines:
        found = SYMBOL.search(ln.code)
        if found:
            return found.group(1)
    return ""


def draw_dot(draw, cx, cy, r, color):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def chevron(draw, x, y, size, color, down):
    if down:
        pts = [(x, y), (x + size, y), (x + size / 2.0, y + size * 0.62)]
    else:
        pts = [(x, y), (x + size * 0.62, y + size / 2.0), (x, y + size)]
    draw.polygon(pts, fill=color)


def build_chrome(cfg, tl, layout, theme):
    F = layout.F
    bg = rgb(theme["bg"])
    chrome = rgb(theme["chrome_bg"])
    line = rgb(theme["chrome_line"])
    dim = rgb(theme["chrome_text"])
    act = rgb(theme["chrome_text_active"])
    image = Image.new("RGB", (layout.plate_w, layout.plate_h), bg)
    d = ImageDraw.Draw(image)
    meta = tl.meta
    file_name = meta.get("file", "lyrics.ts")
    stem = file_name.rsplit(".", 1)[0]
    project = meta.get("project", stem)
    folder = meta.get("folder", "src")
    title = meta.get("title", "")
    symbol = meta.get("symbol", symbol_of(tl))
    branch = meta.get("branch", "main")
    ui = fonts.load("ui_bold", F * 0.34)
    ui_small = fonts.load("ui_regular", F * 0.3)
    ui_tab = fonts.load("ui_regular", F * 0.34)
    d.rectangle([0, 0, layout.plate_w, layout.title_h], fill=chrome)
    d.line([0, layout.title_h, layout.plate_w, layout.title_h], fill=line, width=max(F // 60, 1))
    for k, col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw_dot(d, F * 0.4 + k * F * 0.34, layout.title_h / 2.0, F * 0.09, col)
    label = (title + "  —  " if title else "") + file_name + "  —  " + project
    d.text(
        (layout.sidebar_w + F * 0.6, layout.title_h / 2.0),
        label,
        font=ui_small,
        fill=dim,
        anchor="lm",
    )
    y = layout.title_h
    d.rectangle([0, y, layout.plate_w, y + layout.tab_h], fill=chrome)
    tab_x = layout.sidebar_w
    tabs = [file_name] + list(meta.get("tabs", []))
    for k, name in enumerate(tabs):
        width = ui_tab.getlength(name) + F * 1.5
        fill = rgb(theme["bg"]) if k == 0 else chrome
        d.rectangle([tab_x, y, tab_x + width, y + layout.tab_h], fill=fill)
        if k == 0:
            d.rectangle([tab_x, y, tab_x + width, y + max(F // 28, 2)], fill=rgb(theme["tokens"]["keyword"]))
        badge = rgb(theme["tokens"]["function"])
        d.rounded_rectangle(
            [tab_x + F * 0.25, y + layout.tab_h * 0.32, tab_x + F * 0.55, y + layout.tab_h * 0.68],
            radius=F * 0.05,
            fill=badge,
        )
        d.text(
            (tab_x + F * 0.7, y + layout.tab_h / 2.0),
            name,
            font=ui_tab,
            fill=act if k == 0 else dim,
            anchor="lm",
        )
        d.line([tab_x + width, y, tab_x + width, y + layout.tab_h], fill=line, width=max(F // 80, 1))
        tab_x += width
    y += layout.tab_h
    d.rectangle([layout.sidebar_w, y, layout.plate_w, y + layout.crumb_h], fill=bg)
    crumbs = [p for p in (folder, file_name, symbol) if p]
    cx = layout.sidebar_w + F * 0.6
    for k, part in enumerate(crumbs):
        d.text((cx, y + layout.crumb_h / 2.0), part, font=ui_small, fill=act if k == len(crumbs) - 1 else dim, anchor="lm")
        cx += ui_small.getlength(part) + F * 0.22
        if k < len(crumbs) - 1:
            chevron(d, cx, y + layout.crumb_h / 2.0 - F * 0.07, F * 0.14, line, False)
            cx += F * 0.36
    d.rectangle([0, layout.title_h, layout.sidebar_w, layout.status_y], fill=chrome)
    d.line([layout.sidebar_w, layout.title_h, layout.sidebar_w, layout.status_y], fill=line, width=max(F // 60, 1))
    sy = layout.title_h + F * 0.35
    d.text((F * 0.45, sy), "EXPLORER", font=ui_small, fill=dim, anchor="lm")
    sy += F * 0.62
    chevron(d, F * 0.45, sy - F * 0.07, F * 0.14, act, True)
    d.text((F * 0.8, sy), project.upper(), font=ui, fill=act, anchor="lm")
    sy += F * 0.56
    chevron(d, F * 0.75, sy - F * 0.07, F * 0.14, dim, True)
    d.text((F * 1.1, sy), folder, font=ui_tab, fill=dim, anchor="lm")
    sy += F * 0.56
    d.rectangle([F * 0.35, sy - F * 0.27, layout.sidebar_w - F * 0.2, sy + F * 0.27], fill=line)
    d.text((F * 1.3, sy), file_name, font=ui_tab, fill=act, anchor="lm")
    return np.asarray(image, dtype=np.uint8).copy()


def build_status(layout, tl):
    F = layout.F
    ui_small = fonts.load("ui_regular", F * 0.3)
    image = Image.new("RGB", (layout.plate_w, layout.status_h), (34, 48, 104))
    d = ImageDraw.Draw(image)
    branch = tl.meta.get("branch", "main")
    d.text((F * 0.5, layout.status_h / 2.0), branch, font=ui_small, fill=(214, 224, 250), anchor="lm")
    right = layout.plate_w - F * 0.5
    for text in ("LF", "UTF-8", "TypeScript"):
        d.text((right, layout.status_h / 2.0), text, font=ui_small, fill=(214, 224, 250), anchor="rm")
        right -= ui_small.getlength(text) + F * 0.6
    rgb_f = np.asarray(image, dtype=np.float32)
    return premultiplied(rgb_f, np.ones((layout.status_h, layout.plate_w), dtype=np.float32))


def token_color(theme, kind):
    tokens = theme["tokens"]
    return np.asarray(tokens.get(kind, tokens["plain"]), dtype=np.float32)


class LineLayer:
    def __init__(self, layout, theme, line, glyphs, glyphs_italic, glyphs_num, glyphs_term):
        self.layout = layout
        self.line = line
        terminal = line.kind != "code"
        self.adv = layout.adv_term if terminal else layout.adv
        F = layout.F
        self.x_text = layout.margin + layout.num_w
        width = int(layout.margin * 2 + layout.num_w + math.ceil((len(line.code) + 2) * self.adv))
        height = layout.strip_h
        acc = np.zeros((height, width, 3), dtype=np.float32)
        alpha = np.zeros((height, width), dtype=np.float32)
        base_y = layout.baseline_local()
        if not terminal:
            num = str(line.index + 1)
            nx = self.x_text - F * 0.7 - len(num) * layout.adv_num
            for k, ch in enumerate(num):
                stamp(acc, alpha, glyphs_num.get(ch), nx + k * layout.adv_num, base_y, token_color(theme, "linenum"))
        term_theme = theme["terminal"]
        for k, ch in enumerate(line.code):
            if ch == " ":
                continue
            if terminal:
                if line.kind == "cmd" and k == 0 and ch in "$>%#":
                    color = np.asarray(term_theme["prompt"], dtype=np.float32)
                else:
                    color = np.asarray(term_theme.get(line.kind, term_theme["dim"]), dtype=np.float32)
                glyph = glyphs_term.get(ch)
            else:
                kind = line.types[k]
                color = token_color(theme, kind)
                glyph = (glyphs_italic if kind == "comment" else glyphs).get(ch)
            stamp(acc, alpha, glyph, self.x_text + k * self.adv, base_y, color)
        self.base = premultiplied(acc, alpha)
        self.cache = {}
        self.blend_cache = {}
        self.sigmas = tuple(s * F / 120.0 for s in SIGMAS)

    def level(self, idx):
        if idx == 0:
            return self.base
        if idx not in self.cache:
            self.cache[idx] = blur_rgba(self.base, self.sigmas[idx])
        return self.cache[idx]

    def at_sigma(self, sigma):
        if sigma <= self.sigmas[1] * 0.25:
            return self.base
        top = len(self.sigmas) - 1
        if sigma >= self.sigmas[top]:
            return self.level(top)
        hi = int(np.searchsorted(self.sigmas, sigma, side="right"))
        lo = hi - 1
        frac = (sigma - self.sigmas[lo]) / (self.sigmas[hi] - self.sigmas[lo])
        q = int(round(frac * 5))
        if q == 0:
            return self.level(lo)
        if q == 5:
            return self.level(hi)
        key = (lo, q)
        if key not in self.blend_cache:
            a = self.level(lo).astype(np.float32)
            b = self.level(hi).astype(np.float32)
            self.blend_cache[key] = (a * (1.0 - q / 5.0) + b * (q / 5.0)).astype(np.uint8)
            if len(self.blend_cache) > 24:
                self.blend_cache.pop(next(iter(self.blend_cache)))
        return self.blend_cache[key]


class Plate:
    def __init__(self, cfg, tl, theme):
        self.cfg = cfg
        self.tl = tl
        self.theme = theme
        self.layout = Layout(cfg, tl, theme)
        lay = self.layout
        self.base = build_chrome(cfg, tl, lay, theme)
        self.status = build_status(lay, tl)
        self.glyphs = GlyphCache(lay.font)
        self.glyphs_italic = GlyphCache(lay.font_italic)
        self.glyphs_num = GlyphCache(lay.font_num)
        self.glyphs_term = GlyphCache(lay.font_term)
        args = (self.glyphs, self.glyphs_italic, self.glyphs_num, self.glyphs_term)
        self.layers = [LineLayer(lay, theme, ln, *args) for ln in tl.lines]
        self.term_layers = (
            [LineLayer(lay, theme, ln, *args) for ln in tl.terminal.lines] if tl.terminal else []
        )

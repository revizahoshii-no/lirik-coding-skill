import numpy as np
from PIL import Image, ImageDraw


class GlyphCache:
    def __init__(self, font):
        self.font = font
        self.cache = {}
        self.advance = font.getlength("M")

    def get(self, ch):
        if ch in self.cache:
            return self.cache[ch]
        if ch.isspace():
            self.cache[ch] = None
            return None
        left, top, right, bottom = self.font.getbbox(ch, anchor="ls")
        width = max(int(right - left), 1) + 6
        height = max(int(bottom - top), 1) + 6
        image = Image.new("L", (width, height), 0)
        ImageDraw.Draw(image).text(
            (-left + 3, -top + 3), ch, font=self.font, fill=255, anchor="ls"
        )
        entry = (np.asarray(image, dtype=np.uint8), int(left) - 3, int(top) - 3)
        self.cache[ch] = entry
        return entry


def stamp(layer_rgb, layer_a, glyph, x, y, color, gain=1.0):
    if glyph is None:
        return
    mask, ox, oy = glyph
    h, w = mask.shape
    x0 = int(round(x)) + ox
    y0 = int(round(y)) + oy
    X0 = max(x0, 0)
    Y0 = max(y0, 0)
    X1 = min(x0 + w, layer_a.shape[1])
    Y1 = min(y0 + h, layer_a.shape[0])
    if X1 <= X0 or Y1 <= Y0:
        return
    cov = mask[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32) * (gain / 255.0)
    region_a = layer_a[Y0:Y1, X0:X1]
    region_a[...] = np.minimum(region_a + cov, 1.0)
    layer_rgb[Y0:Y1, X0:X1] += cov[..., None] * np.asarray(color, dtype=np.float32)

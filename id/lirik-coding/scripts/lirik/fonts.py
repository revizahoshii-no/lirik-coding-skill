import os
import shutil
import subprocess
from functools import lru_cache

from PIL import ImageFont

CANDIDATES = {
    "mono_bold": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
        "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "/system/fonts/DroidSansMono.ttf",
    ],
    "mono_italic": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Oblique.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Oblique.ttf",
        "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSansMono-Oblique.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Italic.ttf",
        "/system/fonts/DroidSansMono.ttf",
    ],
    "ui_bold": [
        "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf",
        "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/system/fonts/Roboto-Bold.ttf",
    ],
    "ui_regular": [
        "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf",
        "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/system/fonts/Roboto-Regular.ttf",
    ],
}

PATTERNS = {
    "mono_bold": "monospace:bold",
    "mono_italic": "monospace:italic",
    "ui_bold": "sans-serif:bold",
    "ui_regular": "sans-serif",
}


@lru_cache(maxsize=None)
def find(kind):
    override = os.environ.get("LIRIK_FONT_" + kind.upper())
    if override and os.path.isfile(override):
        return override
    for path in CANDIDATES[kind]:
        if os.path.isfile(path):
            return path
    if shutil.which("fc-match"):
        try:
            out = subprocess.run(
                ["fc-match", PATTERNS[kind], "-f", "%{file}"],
                capture_output=True,
                text=True,
                timeout=10,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            out = ""
        if out and os.path.isfile(out):
            return out
    raise FileNotFoundError(kind)


@lru_cache(maxsize=None)
def load(kind, size):
    return ImageFont.truetype(find(kind), int(round(size)))

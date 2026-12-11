import copy

from .config import load_json

DEFAULT_THEME = {
    "bg": [5, 6, 10],
    "chrome_bg": [9, 11, 18],
    "chrome_line": [26, 30, 46],
    "chrome_text": [150, 160, 184],
    "chrome_text_active": [226, 232, 246],
    "band": [34, 52, 98],
    "cursor": [246, 250, 255],
    "tokens": {
        "keyword": [255, 64, 214],
        "function": [64, 170, 255],
        "property": [30, 224, 238],
        "string": [255, 200, 64],
        "param": [255, 92, 110],
        "variable": [255, 106, 122],
        "number": [255, 160, 70],
        "constant": [255, 170, 60],
        "value": [64, 230, 120],
        "comment": [100, 116, 140],
        "operator": [150, 160, 184],
        "plain": [220, 226, 240],
        "bracket0": [255, 196, 60],
        "bracket1": [200, 110, 255],
        "bracket2": [70, 190, 255],
        "linenum": [88, 98, 122],
    },
    "diag": {
        "error": [255, 70, 90],
        "warning": [255, 190, 60],
        "info": [80, 180, 255],
        "ok": [70, 230, 130],
    },
    "terminal": {
        "bg": [8, 10, 16],
        "cmd": [236, 240, 250],
        "prompt": [70, 230, 130],
        "ok": [70, 240, 140],
        "warn": [255, 200, 64],
        "err": [255, 80, 100],
        "dim": [112, 124, 150],
    },
    "popup": {
        "bg": [18, 22, 36],
        "border": [52, 62, 92],
        "select": [32, 74, 150],
        "text": [214, 222, 240],
        "dim": [124, 136, 164],
    },
}


def merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base


def load_theme(path=None):
    theme = copy.deepcopy(DEFAULT_THEME)
    if path:
        merge(theme, load_json(path))
    return theme


def rgb(theme_value):
    return tuple(int(v) for v in theme_value)

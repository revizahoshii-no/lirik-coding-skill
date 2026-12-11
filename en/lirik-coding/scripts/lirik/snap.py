import copy

import numpy as np

from .score import validate


def hard_errors(score):
    return sum(1 for item in validate(score) if item[0] == "E")


def nearest(times, t):
    if len(times) == 0:
        return None, None
    arr = np.asarray(times, dtype=np.float64)
    i = int(np.argmin(np.abs(arr - t)))
    return float(arr[i]), abs(float(arr[i]) - t)


def marks(score):
    out = []
    for i, line in enumerate(score["lines"]):
        out.append((i, "t0", None, float(line["t0"])))
        for k, anchor in enumerate(line.get("anchors", [])):
            out.append((i, "anchor", k, float(anchor[1])))
    return out


def far_report(score, onsets, limit):
    found = []
    for i, what, _, t in marks(score):
        _, gap = nearest(onsets, t)
        if gap is not None and gap > limit:
            found.append((i + 1, what, t, gap))
    return found


def set_mark(score, index, what, slot, value):
    line = score["lines"][index]
    if what == "t0":
        line["t0"] = round(value, 3)
    else:
        line["anchors"][slot][1] = round(value, 3)


def snap(score, onsets, tolerance):
    result = copy.deepcopy(score)
    baseline = hard_errors(result)
    count = 0
    for index, what, slot, current in marks(result):
        target, gap = nearest(onsets, current)
        if target is None or gap > tolerance or abs(target - current) < 1e-6:
            continue
        set_mark(result, index, what, slot, target)
        if hard_errors(result) > baseline:
            set_mark(result, index, what, slot, current)
        else:
            count += 1
    return result, count

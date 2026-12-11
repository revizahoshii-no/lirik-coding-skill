import json
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from . import fonts
from .messages import msg


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    return json.loads(out.stdout)


def faststart(path):
    with open(path, "rb") as handle:
        head = handle.read(1 << 20)
    moov = head.find(b"moov")
    mdat = head.find(b"mdat")
    return moov != -1 and (mdat == -1 or moov < mdat)


def check_file(path, width, height, fps, duration, expect_audio):
    info = probe(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = info.get("format", {})
    num, _, den = str(video.get("avg_frame_rate", "0/1")).partition("/")
    real_fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    real_duration = float(fmt.get("duration", 0.0))
    checks = {
        "container_mp4": "mp4" in str(fmt.get("format_name", "")),
        "video_h264": video.get("codec_name") == "h264",
        "pix_fmt_yuv420p": video.get("pix_fmt") == "yuv420p",
        "size_ok": video.get("width") == width and video.get("height") == height,
        "fps_ok": abs(real_fps - fps) < 0.05,
        "duration_ok": abs(real_duration - duration) < 0.15,
        "audio_aac": (audio is not None and audio.get("codec_name") == "aac") if expect_audio else True,
        "faststart": faststart(path),
        "extension_mp4": path.lower().endswith(".mp4"),
    }
    return checks, {
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": real_fps,
        "duration": real_duration,
        "video_codec": video.get("codec_name"),
        "pix_fmt": video.get("pix_fmt"),
        "audio_codec": audio.get("codec_name") if audio else None,
        "size_bytes": int(fmt.get("size", 0)),
    }


def contact_sheet(frames, path, cols=4, cell=(270, 480)):
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (0, 0, 0))
    font = fonts.load("ui_bold", 20)
    for k, (t, image) in enumerate(frames):
        tile = Image.fromarray(image).resize(cell, Image.LANCZOS)
        draw = ImageDraw.Draw(tile)
        draw.rectangle([0, cell[1] - 30, 120, cell[1]], fill=(0, 0, 0))
        draw.text((6, cell[1] - 16), "t=%.2fs" % t, font=font, fill=(255, 235, 80), anchor="lm")
        sheet.paste(tile, ((k % cols) * cell[0], (k // cols) * cell[1]))
    sheet.save(path)
    return path


def extract_frames(video, times, width, height):
    out = []
    for t in times:
        proc = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True,
        )
        if len(proc.stdout) == width * height * 3:
            out.append((t, np.frombuffer(proc.stdout, dtype=np.uint8).reshape(height, width, 3)))
    return out


def summarize(records, renderer, file_checks, file_info):
    cfg = renderer.cfg
    tl = renderer.tl
    lay = renderer.layout
    fails = []
    typing = [r for r in records if r["typing"] and r["t"] < tl.pull_t]
    visible = [
        0.04 * cfg.width <= r["cx"] <= 0.96 * cfg.width and 0.08 * cfg.height <= r["cy"] <= 0.92 * cfg.height
        for r in typing
    ]
    visible_ratio = float(np.mean(visible)) if visible else 1.0
    if visible_ratio < 0.97:
        fails.append(msg("qc.fail_cursor", ratio=visible_ratio))
    glyph_px = [0.73 * lay.F * r["scale"] for r in typing]
    min_glyph = float(min(glyph_px)) if glyph_px else 0.0
    min_required = 34.0 * cfg.width / 1080.0
    if glyph_px and min_glyph < min_required:
        fails.append(msg("qc.fail_text", px=min_glyph, need=min_required))
    black = [r["t"] for r in records if r["lum"] < 1.2 and r["fade"] > 0.95 and r["t"] > tl.lines[0].t0 + 0.5]
    if black:
        fails.append(msg("qc.fail_black", count=len(black)))
    for name, ok in file_checks.items():
        if not ok:
            fails.append(msg("qc.fail_file", name=name))
    cy = np.array([r["cy"] for r in typing]) if typing else np.zeros(1)
    cxy = np.array([[r["cx"], r["cy"]] for r in typing]) if len(typing) > 3 else np.zeros((4, 2))
    acc = np.diff(cxy, n=2, axis=0) * cfg.fps * cfg.fps
    report = {
        "passed": not fails,
        "failures": fails,
        "file": file_info,
        "file_checks": file_checks,
        "cursor_visible_ratio": visible_ratio,
        "min_glyph_px": min_glyph,
        "cursor_y_std_px": float(cy.std()),
        "cursor_accel_p99_px_s2": float(np.percentile(np.hypot(acc[:, 0], acc[:, 1]), 99)) if len(acc) else 0.0,
        "camera": renderer.rig.metrics(),
        "frames": len(records),
        "motion_blur_samples_max": int(max((r["samples"] for r in records), default=1)),
    }
    return report


def write_report(report, path):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    return path

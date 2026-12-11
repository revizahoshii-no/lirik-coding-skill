import argparse
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

from lirik import qc
from lirik.compose import Renderer
from lirik.config import PRESETS, load_json, make_config
from lirik.messages import msg
from lirik.score import Analysis, ScoreError, Timeline, validate
from lirik.theme import load_theme


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--score", required=True)
    p.add_argument("--audio")
    p.add_argument("--audio-start", type=float, default=0.0)
    p.add_argument("--analysis")
    p.add_argument("--out", required=True)
    p.add_argument("--preset", default="final", choices=sorted(PRESETS))
    p.add_argument("--theme")
    p.add_argument("--set", dest="overrides", action="append", default=[])
    p.add_argument("--qc-dir")
    p.add_argument("--window", nargs=2, type=float, metavar=("FROM", "TO"))
    p.add_argument("--stills")
    p.add_argument("--stills-dir")
    return p.parse_args(argv)


def audio_codec(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", path],
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


def encoder_command(cfg, out, audio, audio_start, length, copy_audio):
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (cfg.width, cfg.height),
        "-r", str(cfg.fps), "-i", "-",
    ]
    if audio:
        cmd += ["-ss", "%.4f" % audio_start, "-t", "%.4f" % length, "-i", audio]
    cmd += ["-map", "0:v:0"]
    if audio:
        cmd += ["-map", "1:a:0"]
    cmd += [
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", cfg.x264_preset, "-crf", str(cfg.crf),
        "-profile:v", "high", "-r", str(cfg.fps),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
    ]
    if audio:
        cmd += ["-c:a", "copy"] if copy_audio else ["-c:a", "aac", "-b:a", "192k", "-ar", "44100"]
        cmd += ["-shortest"]
    cmd += ["-movflags", "+faststart", "-f", "mp4", out]
    return cmd


def build(args):
    raw = load_json(args.score)
    problems = validate(raw)
    for item in problems:
        sys.stderr.write(("ERROR " if item[0] == "E" else "WARN ") + item[2:] + "\n")
    cfg = make_config(args.preset, args.overrides)
    try:
        tl = Timeline(raw, cfg)
    except ScoreError:
        sys.exit(2)
    theme = load_theme(args.theme)
    analysis = Analysis(load_json(args.analysis) if args.analysis else None)
    return cfg, tl, theme, analysis


def run_stills(args, cfg, renderer):
    times = [float(x) for x in args.stills.split(",") if x.strip()]
    out_dir = args.stills_dir or os.path.splitext(args.out)[0] + "_stills"
    os.makedirs(out_dir, exist_ok=True)
    for t in times:
        image, _, _ = renderer.frame(t, int(round(t * cfg.fps)))
        path = os.path.join(out_dir, "still_%07.3f.png" % t)
        Image.fromarray(image).save(path)
        sys.stderr.write(path + "\n")


def main(argv):
    args = parse_args(argv)
    if not args.out.lower().endswith(".mp4"):
        sys.stderr.write(msg("render.bad_ext", out=args.out) + "\n")
        return 2
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.stderr.write(msg("render.no_ffmpeg") + "\n")
        return 3
    cfg, tl, theme, analysis = build(args)
    started = time.time()
    renderer = Renderer(cfg, tl, theme, analysis)
    if args.stills:
        run_stills(args, cfg, renderer)
        return 0
    t_from, t_to = (0.0, tl.duration)
    if args.window:
        t_from = max(args.window[0], 0.0)
        t_to = min(args.window[1], tl.duration)
    n0 = int(round(t_from * cfg.fps))
    n1 = int(round(t_to * cfg.fps))
    length = (n1 - n0) / cfg.fps
    audio = args.audio if args.audio and os.path.isfile(args.audio) else None
    if args.audio and not audio:
        sys.stderr.write(msg("render.audio_missing", path=args.audio) + "\n")
        return 2
    if audio is None:
        sys.stderr.write(msg("render.no_audio") + "\n")
    copy_audio = bool(audio) and audio_codec(audio) == "aac" and args.audio_start == 0.0 and t_from == 0.0
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    cmd = encoder_command(cfg, args.out, audio, args.audio_start + t_from, length, copy_audio)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    qc_times = np.linspace(t_from + 0.04 * length, t_from + 0.97 * length, cfg.qc_frames)
    qc_index = {int(round(t * cfg.fps)): t for t in qc_times}
    sheet = []
    records = []
    total = max(n1 - n0, 1)
    step = max(total // 20, 1)
    try:
        for n in range(n0, n1):
            t = n / cfg.fps
            image, state, samples = renderer.frame(t, n)
            proc.stdin.write(image.tobytes())
            point, scale, _ = renderer.cursor_screen(t)
            active_line = tl.lines[tl.active_index(t)]
            typing = bool(np.any((active_line.char_t > t - 0.15) & (active_line.char_t <= t)))
            records.append(
                {
                    "typing": typing,
                    "t": t,
                    "cx": float(point[0]),
                    "cy": float(point[1]),
                    "scale": float(scale),
                    "lum": float(image[::8, ::8].mean()),
                    "fade": renderer.lens.fade(t),
                    "samples": samples,
                }
            )
            if n in qc_index:
                sheet.append((t, image[::2, ::2].copy()))
            if (n - n0) % step == 0:
                sys.stderr.write(msg("render.progress", pct=int(100 * (n - n0) / total), t=t, elapsed=time.time() - started) + "\n")
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    code = proc.wait()
    if code != 0:
        sys.stderr.write(msg("render.ffmpeg_failed", err=err) + "\n")
        return 4
    qc_dir = args.qc_dir or os.path.splitext(args.out)[0] + "_qc"
    os.makedirs(qc_dir, exist_ok=True)
    sheet_path = qc.contact_sheet(sheet, os.path.join(qc_dir, "contact_sheet.png"))
    checks, info = qc.check_file(args.out, cfg.width, cfg.height, cfg.fps, length, audio is not None)
    report = qc.summarize(records, renderer, checks, info)
    report_path = qc.write_report(report, os.path.join(qc_dir, "qc_report.json"))
    sys.stderr.write(msg("render.done", out=args.out, sheet=sheet_path, report=report_path, passed=report["passed"]) + "\n")
    print(json.dumps({"video": args.out, "contact_sheet": sheet_path, "qc_report": report_path, "passed": report["passed"]}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

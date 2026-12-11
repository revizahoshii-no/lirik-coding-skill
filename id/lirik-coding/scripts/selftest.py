import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from lirik.messages import msg
from lirik.synth import synthetic_score, synthetic_wav

HERE = os.path.dirname(os.path.abspath(__file__))


class SelftestError(Exception):
    pass


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--dir")
    p.add_argument("--keep", action="store_true")
    return p.parse_args(argv)


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-6:]
        raise SelftestError(" ".join(cmd[:3]) + " -> exit %d: %s" % (proc.returncode, " | ".join(tail)))
    return proc


def need_tools():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SelftestError(tool + " not found on PATH")


def prepare(work):
    wav = synthetic_wav(os.path.join(work, "tone.wav"))
    m4a = os.path.join(work, "tone.m4a")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "aac", "-b:a", "128k", m4a])
    score = os.path.join(work, "score.json")
    with open(score, "w", encoding="utf-8") as handle:
        json.dump(synthetic_score(), handle, ensure_ascii=False)
    return m4a, score


def check_analysis(work, audio, score):
    analysis = os.path.join(work, "analysis.json")
    run([sys.executable, os.path.join(HERE, "analyze_audio.py"), audio, "--out", analysis])
    run([sys.executable, os.path.join(HERE, "validate_score.py"), score, "--analysis", analysis])
    return analysis


def check_render(work, audio, score, analysis):
    out = os.path.join(work, "selftest.mp4")
    run(
        [
            sys.executable, os.path.join(HERE, "render.py"),
            "--score", score, "--audio", audio, "--analysis", analysis,
            "--out", out, "--preset", "draft",
        ]
    )
    with open(os.path.join(work, "selftest_qc", "qc_report.json"), "r", encoding="utf-8") as handle:
        report = json.load(handle)
    if not report.get("passed"):
        raise SelftestError("qc failures: " + "; ".join(report.get("failures", [])))
    bad = [name for name, ok in report.get("file_checks", {}).items() if not ok]
    if bad:
        raise SelftestError("file checks failed: " + ", ".join(bad))
    return out


def main(argv):
    args = parse_args(argv)
    work = args.dir or tempfile.mkdtemp(prefix="lirik_selftest_")
    os.makedirs(work, exist_ok=True)
    try:
        need_tools()
        audio, score = prepare(work)
        analysis = check_analysis(work, audio, score)
        check_render(work, audio, score, analysis)
    except (SelftestError, OSError) as exc:
        sys.stderr.write(msg("selftest.fail", why=exc) + "\n")
        sys.stderr.write(work + "\n")
        return 1
    sys.stderr.write(msg("selftest.pass") + "\n")
    if args.keep or args.dir:
        sys.stderr.write(msg("selftest.kept", out=work) + "\n")
    else:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

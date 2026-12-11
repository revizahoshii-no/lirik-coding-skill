import argparse
import json
import sys

from lirik import snap
from lirik.config import load_json
from lirik.messages import msg
from lirik.score import validate


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("score")
    p.add_argument("--analysis")
    p.add_argument("--far", type=float, default=0.35)
    p.add_argument("--snap", type=float)
    p.add_argument("--write")
    return p.parse_args(argv)


def read(path):
    try:
        return load_json(path)
    except (OSError, ValueError) as exc:
        sys.stderr.write(msg("validate.read_failed", path=path, why=exc) + "\n")
        return None


def report(problems):
    for item in problems:
        sys.stderr.write(("ERROR " if item[0] == "E" else "WARN ") + item[2:] + "\n")


def main(argv):
    args = parse_args(argv)
    if args.snap is not None and (not args.analysis or not args.write):
        sys.stderr.write(msg("validate.need_analysis") + "\n")
        return 2
    raw = read(args.score)
    if raw is None:
        return 2
    problems = validate(raw)
    report(problems)
    errors = sum(1 for item in problems if item[0] == "E")
    if errors:
        sys.stderr.write(msg("validate.failed", errors=errors) + "\n")
        return 1
    warnings = len(problems)
    onsets = []
    if args.analysis:
        analysis = read(args.analysis)
        if analysis is None:
            return 2
        onsets = analysis.get("onsets", [])
        for line, what, t, gap in snap.far_report(raw, onsets, args.far):
            sys.stderr.write("WARN " + msg("validate.far", line=line, what=what, t=t, gap=gap) + "\n")
            warnings += 1
    if args.snap is not None:
        fixed, count = snap.snap(raw, onsets, args.snap)
        with open(args.write, "w", encoding="utf-8") as handle:
            json.dump(fixed, handle, ensure_ascii=False, indent=2)
        sys.stderr.write(msg("validate.snap", count=count, tol=args.snap, out=args.write) + "\n")
    sys.stderr.write(msg("validate.ok", lines=len(raw["lines"]), warnings=warnings) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

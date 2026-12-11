import argparse
import json
import os
import sys

from lirik import audio
from lirik.messages import msg


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("audio")
    p.add_argument("--out", default="analysis.json")
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--length", type=float)
    p.add_argument("--hop", type=float, default=0.02)
    return p.parse_args(argv)


def main(argv):
    args = parse_args(argv)
    if not os.path.isfile(args.audio):
        sys.stderr.write(msg("analyze.no_file", path=args.audio) + "\n")
        return 2
    try:
        stereo = audio.decode(args.audio, args.start, args.length)
    except audio.AudioError as exc:
        if exc.kind == "no_ffmpeg":
            sys.stderr.write(msg("analyze.no_ffmpeg") + "\n")
            return 3
        if exc.kind == "short":
            sys.stderr.write(msg("analyze.short") + "\n")
            return 2
        sys.stderr.write(msg("analyze.decode_failed", err=exc.detail) + "\n")
        return 4
    result = audio.analyze(stereo, args.hop, args.start)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, separators=(",", ":"))
    sys.stderr.write(
        msg(
            "analyze.done",
            out=args.out,
            duration=result["duration"],
            onsets=len(result["onsets"]),
            phrases=len(result["phrases"]),
            climax=result["climax"]["t"],
        )
        + "\n"
    )
    summary = {
        "analysis": args.out,
        "duration": result["duration"],
        "onsets": result["onsets"],
        "phrases": result["phrases"],
        "climax": result["climax"],
    }
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

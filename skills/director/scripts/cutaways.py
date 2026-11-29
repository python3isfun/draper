#!/usr/bin/env python
"""Lay reaction pictures over an episode's sound: cutaways to the listener inside a line.

    python skills/director/scripts/cutaways.py episode.mp4 cutaways.json out.mp4

cutaways.json is a list of {"clip": "lila_garage.mp4", "at": 87.9, "length": 1.3, "from": 2.0}:
the picture of `clip` from `from` seconds (default 1.0, past the first frames) covers the
episode from `at` for `length` seconds. The sound is copied untouched. Put a cutaway on the
second half of a turning line, inside one shot, at least 0.8 s long, ending on the shot's
own cut; never across a cut, and never back to the speaker for less than a second.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def command(episode: Path, cuts: list[dict], out: Path, size: str = "512:896") -> list[str]:
    args = ["ffmpeg", "-loglevel", "error", "-y", "-i", str(episode)]
    filters, last = [], "0:v"
    for k, c in enumerate(cuts, 1):
        args += ["-i", str(c["clip"])]
        start, at, length = float(c.get("from", 1.0)), float(c["at"]), float(c["length"])
        filters.append(f"[{k}:v]trim={start}:{start + length},setpts=PTS-STARTPTS+{at}/TB,"
                       f"scale={size},fps=24[c{k}]")  # fmt: skip
        filters.append(f"[{last}][c{k}]overlay=enable='between(t,{at},{at + length})':"
                       f"eof_action=pass[v{k}]")  # fmt: skip
        last = f"v{k}"
    return [*args, "-filter_complex", ";".join(filters), "-map", f"[{last}]", "-map", "0:a",
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)]  # fmt: skip


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    episode, spec, out = map(Path, sys.argv[1:])
    cuts = json.loads(spec.read_text())
    for c in cuts:
        c["clip"] = (spec.parent / c["clip"]).resolve()
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=s=x:p=0", str(episode)],
                           capture_output=True, text=True, check=True).stdout.strip().replace("x", ":")  # fmt: skip
    subprocess.run(command(episode, cuts, out, probe or "512:896"), check=True)
    print(out)

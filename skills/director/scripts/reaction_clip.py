#!/usr/bin/env python
"""Render a silent reaction clip of a listener: the picture a cutaway is made from.

The video model speaks a line on whichever face is in frame, so the listener can't be cut
to inside a spoken line of a clip. A reaction is rendered on its own, silent, and its
picture is laid over the speaker's sound afterwards (cutaways.py).

    uv run --env-file .env python skills/director/scripts/reaction_clip.py \
        --keyframe data/media/keyframes/<package>/<take>_<n>.jpg \
        --face data/media/generated/<package>/<face>.jpg \
        --who "a woman standing in a brick auto workshop, frame left, looking off frame right" \
        --wearing "an ivory blouse, a burgundy bag strap on her shoulder, dark hair pinned up" \
        --reaction "her guarded look softens and the corner of her mouth lifts" \
        --sounds "a faint shop ventilation hum" --out /tmp/reactions/lila_garage

Start from an approved keyframe that shows the listener alone, in the scene's light. It is
first redrawn with the mouth closed (a keyframe caught mid-word gives a clip that seems to
speak), then rendered for 4 s. Writes <out>.jpg and <out>.mp4. Costs one image and one clip.
"""
from __future__ import annotations

import argparse
import asyncio
import subprocess
from pathlib import Path

STILL = (
    "The film frame in <Picture 1> is <Subject 1>. The face in <Picture 2> is <Subject 2>. "
    "The target image is the same still frame from a live-action short drama, a vertical 9:16 "
    "image. <Subject 1> is fully preserved: the framing, the person's position, clothes, hair "
    "and everything held, the room and the light. <Subject 2> is the person's face: its exact "
    "features, face shape and apparent age. Only the expression changes: the person is "
    "listening to someone outside the frame, lips closed and relaxed, eyes on the speaker. "
    "No lettering is added."
)
CLIP = (
    "[Shot 1] {who}. <Picture 1> is the reference frame of this cut: it matches its framing, "
    "position and light. The person from <Picture 2> wears {wearing}. From 0 to 4 s, the "
    "person listens in silence to someone outside the frame: {reaction}. The lips stay closed "
    "the whole time; nobody speaks. Camera motion: Push in with small amplitude at slow "
    "speed. The only sounds are {sounds}; nobody speaks."
)


def jpeg(path: Path, edge: int) -> bytes:
    """The picture as a JPEG whose short edge is `edge` px."""
    cmd = ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"scale={edge}:-2",
           "-q:v", "3", "-f", "image2pipe", "-vcodec", "mjpeg", "-"]  # fmt: skip
    return subprocess.run(cmd, capture_output=True, check=True).stdout


async def main(a: argparse.Namespace) -> None:
    from drama_agent.design.setup import image_client_from_env
    from drama_agent.imagegen import Reference
    from drama_agent.videogen import VideoReference, video_client_from_env

    images, video = image_client_from_env(), video_client_from_env()
    for client in (images, video):
        if "fixture" in type(client).__name__.lower():
            raise SystemExit(f"{type(client).__name__}: run with `uv run --env-file .env` so "
                             "the real image and video services are used")  # fmt: skip
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    still = out.with_suffix(".jpg")
    if a.keep_mouth:
        still.write_bytes(jpeg(Path(a.keyframe), 1024))
    else:
        refs = [Reference("frame.jpg", jpeg(Path(a.keyframe), 1024)),
                Reference("face.jpg", jpeg(Path(a.face), 1024))]  # fmt: skip
        still.write_bytes((await images.generate(STILL, "1024x1824", a.seed, refs)).data)
    prompt = CLIP.format(who=a.who.rstrip("."), wearing=a.wearing.rstrip("."),
                         reaction=a.reaction.rstrip("."), sounds=a.sounds.rstrip("."))  # fmt: skip
    refs = [VideoReference("p1.jpg", jpeg(still, 768)), VideoReference("p2.jpg", jpeg(Path(a.face), 768))]
    clip = await video.generate(prompt, 4, "9:16", refs, 512, seed=a.seed)
    out.with_suffix(".mp4").write_bytes(clip.data)
    print(out.with_suffix(".mp4"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--keyframe", required=True, help="an approved keyframe of the listener alone")
    p.add_argument("--face", required=True, help="the listener's face picture")
    p.add_argument("--who", required=True, help="the framing in one phrase, as the keyframe shows it")
    p.add_argument("--wearing", required=True)
    p.add_argument("--reaction", required=True, help="what the face and hands do, lips closed")
    p.add_argument("--sounds", default="quiet room tone")
    p.add_argument("--out", required=True, help="output path without extension")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--keep-mouth", action="store_true", help="the keyframe's mouth is already closed")
    asyncio.run(main(p.parse_args()))

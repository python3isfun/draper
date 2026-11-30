"""The LoRA gallery (docs/h3-loras.md): the same shot rendered with each LoRA of a shortlist
and without any, side by side, and the one chosen for new clips.

The catalog (loras.py) says which LoRAs exist; the gallery shows what each does to one of
our own shots. Its clips are our renders, so they live with the other media, under
`lora-gallery/` in the media folder, beside `index.json` (what was rendered and how) and
`selection.json` (the choice). `python -m drama_agent.lora_gallery import <folder>` brings
in a folder of rendered samples.

A chosen LoRA rides with each new clip's job (videogen.VideoLora). The route has to offer
it by name: a LoRA is loaded on the video server, never sent by the caller.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from .videogen import VideoLora

FOLDER = "lora-gallery"
INDEX = "index.json"
SELECTION = "selection.json"


class Rendered(BaseModel):
    """One rendered clip of the gallery's shot."""

    file: str  # in the gallery folder
    poster: str = ""
    steps: int | None = None
    render_s: float | None = None
    peak_gb: float | None = None  # the server's peak GPU memory for the job


class Sample(Rendered):
    """The shot rendered with one LoRA. `key` is the name the video route knows it by."""

    key: str
    lora_id: str  # catalog id (loras.py)
    lora_file: str
    strength: float = 1.0
    alpha: int | None = None
    flow_shift: float | None = None
    audio_flow_shift: float | None = None
    trigger: str = ""  # goes first in the prompt
    set_s: float | None = None  # how long the server took to load it
    size_mb: int | None = None
    error: str = ""  # why there is no clip


class Gallery(BaseModel):
    shot: str = ""
    about: str = ""
    rendered_on: str = ""
    size: str = ""  # of the clips, e.g. 512x896
    seed: int | None = None
    baseline: Rendered | None = None
    samples: list[Sample] = Field(default_factory=list)

    def sample(self, key: str) -> Sample | None:
        return next((s for s in self.samples if s.key == key), None)


def folder(media_root: Path) -> Path:
    return Path(media_root) / FOLDER


def load_gallery(media_root: Path) -> Gallery:
    path = folder(media_root) / INDEX
    if not path.is_file():
        return Gallery()
    return Gallery(**json.loads(path.read_text(encoding="utf-8")))


def save_gallery(media_root: Path, gallery: Gallery) -> None:
    folder(media_root).mkdir(parents=True, exist_ok=True)
    (folder(media_root) / INDEX).write_text(
        json.dumps(gallery.model_dump(), indent=1) + "\n", encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# The choice


def selected(media_root: Path) -> str | None:
    """The key of the LoRA chosen for new clips, or None. A choice whose sample is gone
    (a re-imported gallery without it) no longer counts."""
    path = folder(media_root) / SELECTION
    if not path.is_file():
        return None
    key = json.loads(path.read_text(encoding="utf-8")).get("key")
    return key if key and load_gallery(media_root).sample(key) else None


def select(media_root: Path, key: str | None) -> str | None:
    """Choose a LoRA by its sample key (None: no LoRA). Raises KeyError for a key the
    gallery doesn't have, ValueError for a sample that never rendered."""
    if key is not None:
        sample = load_gallery(media_root).sample(key)
        if sample is None:
            raise KeyError(key)
        if not sample.file:
            raise ValueError(f"{key} has no rendered sample to judge it by")
    folder(media_root).mkdir(parents=True, exist_ok=True)
    (folder(media_root) / SELECTION).write_text(
        json.dumps({"key": key, "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}) + "\n",
        encoding="utf-8",
    )
    return key


def video_lora(media_root: Path, key: str) -> VideoLora | None:
    """What a clip's job sends for the LoRA `key`: its name and the settings its sample was
    rendered with."""
    sample = load_gallery(media_root).sample(key)
    if sample is None:
        return None
    return VideoLora(
        name=sample.key,
        strength=sample.strength,
        steps=sample.steps,
        flow_shift=sample.flow_shift,
        audio_flow_shift=sample.audio_flow_shift,
        trigger=sample.trigger,
    )


# ---------------------------------------------------------------------------
# Bringing in rendered samples


def _poster(clip: Path, out: Path) -> bool:
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(clip), "-frames:v", "1",
             "-q:v", "3", str(out)],
            check=True, capture_output=True, timeout=60,
        )  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return False
    return out.is_file()


def _copy(src_dir: Path, name: str, dest: Path) -> tuple[str, str]:
    """(file, poster) of the clip `name`.mp4 copied into the gallery, or ("", "")."""
    src = src_dir / f"{name}.mp4"
    if not src.is_file():
        return "", ""
    shutil.copyfile(src, dest / src.name)
    poster = dest / f"{name}.jpg"
    return src.name, poster.name if _poster(dest / src.name, poster) else ""


def import_samples(src_dir: Path, media_root: Path, lora_ids: dict[str, str] | None = None,
                   about: str = "") -> Gallery:  # fmt: skip
    """Read `results.json` and the clips beside it (what the render script on the server
    writes: a baseline and one clip per LoRA key) into the gallery, replacing it.
    `lora_ids` maps a key to its catalog id when the results name only the repository."""
    src_dir = Path(src_dir)
    raw = json.loads((src_dir / "results.json").read_text(encoding="utf-8"))
    dest = folder(media_root)
    dest.mkdir(parents=True, exist_ok=True)
    base = raw.get("baseline") or {}
    file, poster = _copy(src_dir, raw.get("baseline_name", "base14"), dest)
    gallery = Gallery(
        shot=raw.get("shot", ""),
        about=about or raw.get("about", ""),
        rendered_on=raw.get("rendered_on") or datetime.now(UTC).strftime("%Y-%m-%d"),
        size=base.get("size") or "",
        seed=raw.get("seed"),
        baseline=Rendered(file=file, poster=poster, steps=raw.get("baseline_steps"),
                          render_s=base.get("render_s"), peak_gb=base.get("peak_gb"))
        if file else None,
    )  # fmt: skip
    for key, s in (raw.get("samples") or {}).items():
        # The steady numbers: a second render, when there is one, is past the memory spike
        # that follows loading a LoRA.
        run = s.get("second") or s.get("first") or {}
        ok = (s.get("first") or {}).get("status") == "completed"
        file, poster = _copy(src_dir, key, dest) if ok else ("", "")
        gallery.samples.append(Sample(
            key=key,
            lora_id=(lora_ids or {}).get(key) or f"hf:{s.get('repo', '')}",
            lora_file=s.get("file", ""),
            strength=s.get("strength") or 1.0,
            alpha=s.get("alpha"),
            steps=s.get("steps"),
            flow_shift=s.get("flow_shift"),
            audio_flow_shift=s.get("audio_flow_shift"),
            trigger=s.get("trigger") or "",
            set_s=s.get("set_s"),
            size_mb=s.get("size_mb"),
            file=file,
            poster=poster,
            render_s=run.get("render_s"),
            peak_gb=run.get("peak_gb"),
            error="" if file else str(s.get("error") or (s.get("first") or {}).get("error")
                                      or "no clip was rendered")[:300],
        ))  # fmt: skip
    save_gallery(media_root, gallery)
    return gallery


def _main(argv: list[str] | None = None) -> int:
    from .config import load_dotenv
    from .media import media_from_env

    p = argparse.ArgumentParser(prog="python -m drama_agent.lora_gallery")
    sub = p.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import", help="bring in a folder of rendered samples (results.json)")
    imp.add_argument("folder", type=Path)
    imp.add_argument("--about", default="", help="a line on the shot that was rendered")
    sub.add_parser("show", help="print the gallery and the choice")
    args = p.parse_args(argv)
    load_dotenv()
    root = media_from_env().root
    if args.cmd == "import":
        g = import_samples(args.folder, root, about=args.about)
        done = len([s for s in g.samples if s.file])
        print(f"{done} of {len(g.samples)} samples in {folder(root)}")
        return 0
    g, chosen = load_gallery(root), selected(root)
    print(f"{g.shot or 'no gallery'}  {g.size}  rendered {g.rendered_on}")
    for s in g.samples:
        mark = "*" if s.key == chosen else " "
        print(f"{mark} {s.key:10} {s.render_s or '-':>6} s  {s.lora_id}  {s.error}")
    return 0


if __name__ == "__main__":
    from drama_agent.lora_gallery import _main as main

    raise SystemExit(main())

"""A catalog of popular community LoRAs for MiniMax-H3 (video) and MiniMax-H3-Image
(docs/h3-loras.md).

Two files in `catalogs/`:

- `h3_loras.json`: a snapshot of what Hugging Face and Civitai list, ranked by downloads.
  `python -m drama_agent.loras refresh` rewrites it; the app never fetches it by itself.
- `h3_lora_notes.json`: what we know beyond the listing, written by hand: which file and
  settings to use for which task, and what a test on our own server showed.

The catalog says which LoRAs exist. The gallery (lora_gallery.py) shows what a shortlist of
them does to one of our own shots, and holds the one chosen for new clips.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode

from pydantic import BaseModel, Field

log = logging.getLogger(__name__)

CATALOG_DIR = Path(__file__).parent / "catalogs"
SNAPSHOT = CATALOG_DIR / "h3_loras.json"
NOTES = CATALOG_DIR / "h3_lora_notes.json"

Base = Literal["video", "image"]
Kind = Literal["speed", "look", "character", "motion", "camera", "effect", "tool", "other"]
KINDS: tuple[str, ...] = ("speed", "look", "character", "motion", "camera", "effect", "tool", "other")  # fmt: skip
BASES: tuple[str, ...] = ("video", "image")

# The model each source names, per base.
HF_BASE = {"video": "MiniMaxAI/MiniMax-H3", "image": "MiniMaxAI/MiniMax-H3-Image"}
CIVITAI_BASE = {"video": "MiniMax H3", "image": "MiniMax H3 Image"}

PER_SOURCE = 40  # the most downloaded of each source and base
MIN_DOWNLOADS = 1000  # all-time; under this a listing is not "popular"
MAX_FILES = 40

# Civitai rates a listing's preview pictures with bit flags: 1 PG, 2 PG-13, 4 R, 8 X, 16 XXX.
CIVITAI_EXPLICIT = 8 | 16
# Listings a work catalog leaves out whatever their numbers: adult content, and LoRAs made to
# reproduce a real person (docs/content-safety-and-likeness.md).
_BLOCKED = re.compile(
    r"nsfw|nude|naked|porn|sex|boob|tits|breast|erotic|fetish|lingerie|stocking|bikini|"
    r"undress|likeness|celebrit|deepfake|face\s?swap",
    re.IGNORECASE,
)


def _any(*words: str) -> str:
    return "|".join(words)


# What a LoRA is for, from its name and tags: the first kind with a match. Tool first (a
# "realism slider" or an upscaler is a tool whatever else its name says), then speed (a
# "turbo style" pack is a speed LoRA).
_KIND_WORDS: tuple[tuple[str, str], ...] = (
    ("tool", _any(
        "upscal", "outpaint", "inpaint", "restor", "slider", "deblur", "denois", "regenerat",
        r"anti.?burn", "training.adapter", "enhancer",
    )),
    ("speed", _any(
        "turbo", "distill", r"\d\s?-?\s?step", r"\bnfe\b", "accelerat", "pdmd", "dmad",
        "hyperflow", r"few.?step", "lightx2v", r"\bfast",
    )),
    ("camera", r"orbit|\bpov\b|camera|stabiliz|dolly|bullet.?time|cross.?view|360|drone"),
    ("motion", r"motion|action|fight|combat|dance|wushu|gunf|continuity|animate"),
    ("character", r"\bcharacter\b|\bpersona\b|fictional"),
    ("look", _any(
        "style", "realis", "cinema", "photo", "film", "anime", "look", "skin", "grain",
        "texture", "aesthetic", "fantasy", "illustrat", "portrait", "lighting",
    )),
    ("effect", r"\bvfx\b|effect|transform|morph|explosion|ripple|melt"),
)  # fmt: skip

# Which request a LoRA was trained for, from its name, tags and file names.
_TASK_WORDS: tuple[tuple[str, str], ...] = (
    ("ref2va", r"ref2va?|r2va?|reference.to.video"),
    ("fl2va", r"fl2va?|i2va?|image.to.video"),
    ("t2va", r"t2va?|text.to.video"),
)


class Recipe(BaseModel):
    """One file of a LoRA and the settings to run it with."""

    file: str
    task: str  # ref2va, fl2va, t2va or image
    # What the request sends as num_inference_steps: the number of points on the noise
    # schedule, one more than the model evaluations. None keeps the server's default.
    steps: int | None = None
    flow_shift: float | None = None
    audio_flow_shift: float | None = None
    strength: float = 1.0
    alpha: int | None = None
    trigger: str = ""
    source: str = ""  # where these settings come from


class Tested(BaseModel):
    """What a test on our own server showed."""

    on: str  # date
    file: str
    summary: str
    baseline_s: float | None = None
    lora_s: float | None = None
    peak_gb: float | None = None
    baseline_peak_gb: float | None = None


class Lora(BaseModel):
    id: str  # "hf:<owner>/<repo>" or "civitai:<model id>"
    source: Literal["huggingface", "civitai"]
    name: str
    author: str = ""
    url: str
    base: Base
    kind: Kind = "other"
    tasks: list[str] = Field(default_factory=list)
    downloads: int = 0  # all-time
    downloads_month: int | None = None  # Hugging Face only
    likes: int = 0
    license: str = ""
    tags: list[str] = Field(default_factory=list)
    triggers: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    size_mb: int | None = None  # Civitai: the first file of the newest version
    updated: str = ""  # date
    # From the notes file.
    recipes: list[Recipe] = Field(default_factory=list)
    note: str = ""
    tested: Tested | None = None


class Catalog(BaseModel):
    fetched_at: str = ""
    items: list[Lora] = Field(default_factory=list)


def kind_of(name: str, tags: list[str]) -> str:
    text = " ".join([name, *tags]).replace("_", " ")
    for kind, words in _KIND_WORDS:
        if re.search(words, text, re.IGNORECASE):
            return kind
    return "other"


def tasks_of(base: str, name: str, tags: list[str], files: list[str]) -> list[str]:
    if base == "image":
        return ["image"]
    text = " ".join([name, *tags, *files]).replace("_", " ").replace("-", " ")
    return [
        task for task, words in _TASK_WORDS if re.search(rf"\b({words})\b", text, re.IGNORECASE)
    ]


def blocked(name: str, tags: list[str]) -> bool:
    return bool(_BLOCKED.search(" ".join([name, *tags])))


# ---------------------------------------------------------------------------
# Reading the listings


def _from_hf(raw: dict, base: str) -> Lora | None:
    repo = raw["id"]
    tags = [t for t in raw.get("tags", []) if ":" not in t and t not in {"lora", "region"}]
    if blocked(repo, tags):
        return None
    files = [s["rfilename"] for s in raw.get("siblings") or []
             if s.get("rfilename", "").endswith(".safetensors")]  # fmt: skip
    license_ = next((t.split(":", 1)[1] for t in raw.get("tags", []) if t.startswith("license:")), "")  # fmt: skip
    name = repo.split("/", 1)[-1]
    return Lora(
        id=f"hf:{repo}",
        source="huggingface",
        name=name,
        author=repo.split("/", 1)[0],
        url=f"https://huggingface.co/{repo}",
        base=base,
        kind=kind_of(name, tags),
        tasks=tasks_of(base, name, tags, files),
        downloads=int(raw.get("downloadsAllTime") or raw.get("downloads") or 0),
        downloads_month=raw.get("downloads"),
        likes=int(raw.get("likes") or 0),
        license=license_,
        tags=tags[:8],
        files=sorted(files)[:MAX_FILES],
        updated=(raw.get("lastModified") or "")[:10],
    )


def _from_civitai(raw: dict, base: str, keep: set[str]) -> Lora | None:
    lora_id = f"civitai:{raw['id']}"
    tags = [str(t) for t in raw.get("tags") or []]
    if raw.get("nsfw") or raw.get("poi") or raw.get("minor") or blocked(raw.get("name", ""), tags):
        return None
    # A hand-noted listing stays even when some of its preview pictures are rated explicit.
    if int(raw.get("nsfwLevel") or 0) & CIVITAI_EXPLICIT and lora_id not in keep:
        return None
    version = (raw.get("modelVersions") or [{}])[0]
    first = (version.get("files") or [{}])[0]
    stats = raw.get("stats") or {}
    name = raw.get("name", "").strip()
    files = [f["name"] for f in version.get("files") or [] if f.get("name")]
    return Lora(
        id=lora_id,
        source="civitai",
        name=name,
        author=(raw.get("creator") or {}).get("username", ""),
        url=f"https://civitai.com/models/{raw['id']}",
        base=base,
        kind=kind_of(name, tags),
        tasks=tasks_of(base, name, tags, files),
        downloads=int(stats.get("downloadCount") or 0),
        likes=int(stats.get("thumbsUpCount") or 0),
        license="see listing",
        tags=tags[:8],
        triggers=[w.strip() for w in version.get("trainedWords") or [] if w.strip()][:6],
        files=files[:MAX_FILES],
        size_mb=round(first["sizeKB"] / 1024) if first.get("sizeKB") else None,
        updated=(version.get("publishedAt") or "")[:10],
    )


Fetch = Callable[[str], Any]


def _http_fetch(url: str) -> Any:
    import httpx

    # No account, key or contact detail goes with the request: both listings are public.
    try:
        resp = httpx.get(
            url, headers={"User-Agent": "lora-catalog"}, timeout=60, follow_redirects=True
        )
        resp.raise_for_status()
    except httpx.HTTPError as e:
        raise RuntimeError(f"{url.split('?')[0]}: {e}") from e
    return resp.json()


def _hf_url(base: str, limit: int) -> str:
    query = [("filter", f"base_model:adapter:{HF_BASE[base]}"), ("sort", "downloads"),
             ("direction", "-1"), ("limit", str(limit)),
             *[("expand[]", f) for f in ("downloads", "downloadsAllTime", "likes", "tags",
                                         "siblings", "lastModified")]]  # fmt: skip
    return "https://huggingface.co/api/models?" + urlencode(query)


def _civitai_url(base: str, limit: int) -> str:
    query = {"types": "LORA", "baseModels": CIVITAI_BASE[base], "sort": "Most Downloaded",
             "limit": str(limit), "nsfw": "false"}  # fmt: skip
    return "https://civitai.com/api/v1/models?" + urlencode(query)


def fetch_listings(fetch: Fetch = _http_fetch, limit: int = PER_SOURCE,
                   keep: set[str] | None = None) -> list[Lora]:  # fmt: skip
    """The most downloaded LoRAs of both sources and both bases, plus every listing in
    `keep` (ids from the notes file) that the top lists miss."""
    keep = keep or set()
    found: dict[str, Lora] = {}
    for base in BASES:
        for raw in fetch(_hf_url(base, limit)):
            if lora := _from_hf(raw, base):
                found[lora.id] = lora
        for raw in fetch(_civitai_url(base, limit)).get("items", []):
            if lora := _from_civitai(raw, base, keep):
                found[lora.id] = lora
    for lora_id in sorted(keep - found.keys()):
        source, _, ref = lora_id.partition(":")
        try:
            if source == "hf":
                raw = fetch(f"https://huggingface.co/api/models/{ref}?"
                            + urlencode([("expand[]", f) for f in (
                                "downloads", "downloadsAllTime", "likes", "tags", "siblings",
                                "lastModified", "cardData")]))  # fmt: skip
                card_base = str((raw.get("cardData") or {}).get("base_model", ""))
                base = "image" if card_base.endswith("H3-Image") or "image" in ref.lower() else "video"  # fmt: skip
                lora = _from_hf(raw, base)
            else:
                raw = fetch(f"https://civitai.com/api/v1/models/{ref}")
                version = (raw.get("modelVersions") or [{}])[0]
                base = "image" if version.get("baseModel") == CIVITAI_BASE["image"] else "video"
                lora = _from_civitai(raw, base, keep)
        except (OSError, RuntimeError, LookupError, ValueError) as e:
            # A noted listing that was taken down or can't be read: the note stays, unlisted.
            log.warning("LoRA %s is noted but could not be listed: %s", lora_id, e)
            continue
        if lora:
            found[lora.id] = lora
    popular = [x for x in found.values() if x.downloads >= MIN_DOWNLOADS or x.id in keep]
    return sorted(popular, key=lambda x: (-x.downloads, x.id))


# ---------------------------------------------------------------------------
# The catalog


def load_notes(path: Path | None = None) -> dict[str, dict]:
    path = path or NOTES
    if not path.is_file():
        return {}
    return {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items()
            if not k.startswith("_")}  # fmt: skip


def with_notes(lora: Lora, notes: dict[str, dict]) -> Lora:
    """The listing with what the notes file says about it: a note's kind and tasks replace
    the guessed ones."""
    note = notes.get(lora.id)
    if not note:
        return lora
    return lora.model_copy(update={
        "kind": note.get("kind", lora.kind),
        "tasks": note.get("tasks", lora.tasks),
        "recipes": [Recipe(**r) for r in note.get("recipes", [])],
        "note": note.get("note", ""),
        "tested": Tested(**note["tested"]) if note.get("tested") else None,
    })  # fmt: skip


def load_catalog(snapshot: Path | None = None, notes: Path | None = None) -> Catalog:
    snapshot = snapshot or SNAPSHOT
    if not snapshot.is_file():
        return Catalog()
    raw = json.loads(snapshot.read_text(encoding="utf-8"))
    known = load_notes(notes)
    items = [with_notes(Lora(**x), known) for x in raw.get("items", [])]
    return Catalog(fetched_at=raw.get("fetched_at", ""), items=items)


def search(items: list[Lora], base: str | None = None, kind: str | None = None,
           task: str | None = None, q: str | None = None, tested: bool = False) -> list[Lora]:  # fmt: skip
    words = (q or "").lower().split()
    out = []
    for x in items:
        if base and x.base != base or kind and x.kind != kind or task and task not in x.tasks:
            continue
        if tested and x.tested is None:
            continue
        hay = " ".join([x.name, x.author, *x.tags, *x.triggers]).lower()
        if all(w in hay for w in words):
            out.append(x)
    return out


def refresh(fetch: Fetch = _http_fetch, snapshot: Path | None = None,
            notes: Path | None = None, limit: int = PER_SOURCE) -> Catalog:  # fmt: skip
    """Fetch the listings and rewrite the snapshot. The notes file is read, never written."""
    snapshot = snapshot or SNAPSHOT
    items = fetch_listings(fetch, limit, keep=set(load_notes(notes)))
    cat = Catalog(fetched_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), items=items)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    snapshot.write_text(
        json.dumps(cat.model_dump(exclude={"items": {"__all__": {"recipes", "note", "tested"}}}),
                   indent=1, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    return cat


def _main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m drama_agent.loras")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("refresh", help="fetch the listings and rewrite the snapshot")
    r.add_argument("--limit", type=int, default=PER_SOURCE, help="listings per source and base")
    ls = sub.add_parser("list", help="print the catalog")
    ls.add_argument("--base", choices=BASES)
    ls.add_argument("--kind", choices=KINDS)
    ls.add_argument("--task")
    args = p.parse_args(argv)
    if args.cmd == "refresh":
        cat = refresh(limit=args.limit)
        print(f"{len(cat.items)} LoRAs written to {SNAPSHOT}")
        return 0
    cat = load_catalog()
    for x in search(cat.items, args.base, args.kind, args.task):
        mark = " [tested]" if x.tested else " [recipe]" if x.recipes else ""
        print(f"{x.downloads:>9}  {x.base:5} {x.kind:9} {x.id}  {x.name}{mark}")
    print(f"fetched {cat.fetched_at or 'never'}")
    return 0


if __name__ == "__main__":
    from drama_agent.loras import _main as main

    raise SystemExit(main())

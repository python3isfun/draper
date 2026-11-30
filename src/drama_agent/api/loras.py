"""LoRAs (docs/h3-loras.md): the gallery, where the same shot is compared with and without
each LoRA of a shortlist and one is chosen for new clips (lora_gallery.py), and the catalog
of what the community has published (loras.py)."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import lora_gallery
from ..loras import BASES, KINDS, Lora, load_catalog, search
from ..videogen import VideoGenError

GALLERY = "/v1/lora-gallery"


class LoraList(BaseModel):
    fetched_at: str
    total: int  # in the whole catalog
    kinds: dict[str, int]  # of the whole catalog, for the filter
    items: list[Lora]


class RenderedView(BaseModel):
    url: str
    poster_url: str | None
    steps: int | None
    render_s: float | None
    peak_gb: float | None


class SampleView(RenderedView):
    key: str
    lora_id: str
    name: str  # the listing's, or the file's when the catalog doesn't have it
    author: str
    listing_url: str
    kind: str
    lora_file: str
    strength: float
    flow_shift: float | None
    audio_flow_shift: float | None
    trigger: str
    set_s: float | None
    size_mb: int | None
    error: str
    selected: bool
    # The video route offers it by this name, so a clip can be rendered with it.
    available: bool


class GalleryView(BaseModel):
    shot: str
    about: str
    rendered_on: str
    size: str
    seed: int | None
    baseline: RenderedView | None
    samples: list[SampleView]
    selected: str | None
    video_model: str
    # Why nothing is available, when the route could not be asked.
    route_error: str


class SelectRequest(BaseModel):
    key: str | None = None  # None: render without a LoRA


def register(app: FastAPI, ctx: Any) -> None:
    media, video = ctx.media, ctx.video
    _file = ctx._file

    def _url(name: str) -> str:
        return f"{GALLERY}/files/{name}"

    async def _offered() -> tuple[list[str] | None, str]:
        """(the names the route offers, or None for any; why it could not be asked)."""
        try:
            return await video.offered_loras(), ""
        except VideoGenError as e:
            return [], str(e)

    async def _view() -> GalleryView:
        g = lora_gallery.load_gallery(media.root)
        chosen = lora_gallery.selected(media.root)
        offered, error = await _offered()
        listings = {x.id: x for x in load_catalog().items}

        def rendered(r: lora_gallery.Rendered) -> dict:
            return {"url": _url(r.file) if r.file else "",
                    "poster_url": _url(r.poster) if r.poster else None,
                    "steps": r.steps, "render_s": r.render_s, "peak_gb": r.peak_gb}  # fmt: skip

        samples = []
        for s in g.samples:
            listing = listings.get(s.lora_id)
            samples.append(SampleView(
                **rendered(s),
                key=s.key, lora_id=s.lora_id,
                name=listing.name if listing else s.lora_file,
                author=listing.author if listing else "",
                listing_url=listing.url if listing else "",
                kind=listing.kind if listing else "other",
                lora_file=s.lora_file, strength=s.strength, flow_shift=s.flow_shift,
                audio_flow_shift=s.audio_flow_shift, trigger=s.trigger, set_s=s.set_s,
                size_mb=s.size_mb, error=s.error, selected=s.key == chosen,
                available=bool(s.file) and (offered is None or s.key in offered),
            ))  # fmt: skip
        return GalleryView(
            shot=g.shot, about=g.about, rendered_on=g.rendered_on, size=g.size, seed=g.seed,
            baseline=RenderedView(**rendered(g.baseline)) if g.baseline else None,
            samples=samples, selected=chosen, video_model=video.model_id, route_error=error,
        )  # fmt: skip

    @app.get(GALLERY, response_model=GalleryView)
    async def gallery() -> GalleryView:
        """The comparison: one shot without a LoRA and with each of the shortlist."""
        return await _view()

    @app.get(GALLERY + "/files/{name}")
    async def gallery_file(name: str) -> FileResponse:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+\.(mp4|jpg)", name):
            raise HTTPException(404, "file not found")
        return _file(f"{lora_gallery.FOLDER}/{name}",
                     "video/mp4" if name.endswith(".mp4") else "image/jpeg")  # fmt: skip

    @app.put(GALLERY + "/selection", response_model=GalleryView)
    async def choose(req: SelectRequest) -> GalleryView:
        """Choose the LoRA new clips are rendered with (key null: none). A LoRA the video
        route doesn't offer can't be chosen: every clip would fail."""
        if req.key is not None:
            sample = lora_gallery.load_gallery(media.root).sample(req.key)
            if sample is None:
                raise HTTPException(404, f"no LoRA {req.key} in the gallery")
            if not sample.file:
                raise HTTPException(409, f"{req.key} has no rendered sample to judge it by")
            offered, error = await _offered()
            if offered is not None and req.key not in offered:
                raise HTTPException(
                    409,
                    error
                    or (
                        f"the video route ({video.model_id}) does not offer {req.key} yet: "
                        "the LoRA has to be set up on the route before clips can use it"
                    ),
                )
        lora_gallery.select(media.root, req.key)
        return await _view()

    @app.get("/v1/loras", response_model=LoraList)
    async def list_loras(
        base: str | None = Query(None, description="video or image"),
        kind: str | None = Query(None, description="speed, look, character, ..."),
        task: str | None = Query(None, description="ref2va, fl2va, t2va or image"),
        q: str | None = Query(None, max_length=100, description="words in name, author, tags"),
        tested: bool = Query(False, description="only those run on our own server"),
    ) -> LoraList:
        """The catalog, most downloaded first."""
        if base and base not in BASES:
            raise HTTPException(422, f"base is one of: {', '.join(BASES)}")
        if kind and kind not in KINDS:
            raise HTTPException(422, f"kind is one of: {', '.join(KINDS)}")
        cat = load_catalog()
        return LoraList(
            fetched_at=cat.fetched_at,
            total=len(cat.items),
            kinds=dict(Counter(x.kind for x in cat.items)),
            items=search(cat.items, base, kind, task, q, tested),
        )

    @app.get("/v1/loras/{lora_id:path}", response_model=Lora)
    async def get_lora(lora_id: str) -> Lora:
        found = next((x for x in load_catalog().items if x.id == lora_id), None)
        if found is None:
            raise HTTPException(404, f"no LoRA {lora_id} in the catalog")
        return found

"""The LoRA catalog (loras.py, docs/h3-loras.md): popular community LoRAs for the H3 video
and image models, with what we know about running them. Read-only."""

from __future__ import annotations

from collections import Counter

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from ..loras import BASES, KINDS, Lora, load_catalog, search


class LoraList(BaseModel):
    fetched_at: str
    total: int  # in the whole catalog
    kinds: dict[str, int]  # of the whole catalog, for the filter
    items: list[Lora]


def register(app: FastAPI) -> None:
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

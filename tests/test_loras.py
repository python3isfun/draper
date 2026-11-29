"""The LoRA catalog (docs/h3-loras.md): listings from Hugging Face and Civitai, our notes."""

import json

from fastapi.testclient import TestClient

from drama_agent import loras
from drama_agent.api import create_app
from drama_agent.loras import (
    Lora,
    blocked,
    fetch_listings,
    kind_of,
    load_catalog,
    refresh,
    search,
    tasks_of,
)


def hf(repo, downloads, tags=(), files=(), likes=1):
    return {"id": repo, "downloads": downloads // 2, "downloadsAllTime": downloads, "likes": likes,
            "tags": ["lora", *tags], "lastModified": "2026-11-20T10:00:00.000Z",
            "siblings": [{"rfilename": f} for f in files]}  # fmt: skip


def civitai(model_id, name, downloads, **extra):
    return {"id": model_id, "name": name, "nsfw": False, "nsfwLevel": 1, "poi": False,
            "minor": False, "tags": ["style"], "creator": {"username": "someone"},
            "stats": {"downloadCount": downloads, "thumbsUpCount": 7},
            "modelVersions": [{"baseModel": "MiniMax H3", "trainedWords": ["cinegrade "],
                               "publishedAt": "2026-10-01T00:00:00.000Z",
                               "files": [{"name": "look.safetensors", "sizeKB": 153600}]}],
            **extra}  # fmt: skip


def fake_fetch(hf_video=(), hf_image=(), civitai_video=(), civitai_image=(), single=None):
    """The four listings by URL; `single` answers a request for one listing."""

    def fetch(url):
        if "huggingface.co/api/models?" in url:
            return list(hf_image if "H3-Image" in url else hf_video)
        if "civitai.com/api/v1/models?" in url:
            return {"items": list(civitai_image if "H3+Image" in url else civitai_video)}
        if single and url.split("?")[0] in single:
            return single[url.split("?")[0]]
        raise RuntimeError(f"gone: {url}")

    return fetch  # fmt: skip


def test_kind_comes_from_the_name_and_tags():
    assert kind_of("Minimax-h3-Turbo", ["distillation"]) == "speed"
    assert kind_of("pdmd_4NFE_lora", []) == "speed"
    assert kind_of("MiniMax-H3-Realism-People-LoRA", []) == "look"
    assert kind_of("Minimax H3 Cinematic V2", ["movie"]) == "look"
    assert kind_of("MiniMax-H3-360-Orbit-LoRA", []) == "camera"
    assert kind_of("H3-Fight-Flow", []) == "motion"
    # A tool whatever else its name says.
    assert kind_of("[MMH3] Realism Slider", ["style"]) == "tool"
    assert kind_of("MiniMax-H3-Upscaler", []) == "tool"
    assert kind_of("Pika-H3-Flex", []) == "other"


def test_tasks_come_from_the_file_names():
    files = ["minimax_h3_fl2v_turbo_8step.safetensors", "minimax_h3_ref2v_turbo_8step.safetensors"]
    assert tasks_of("video", "Minimax-h3-Turbo", [], files) == ["ref2va", "fl2va"]
    assert tasks_of("video", "people-t2v-i2v-r2v", [], []) == ["ref2va", "fl2va", "t2va"]
    assert tasks_of("video", "Some Style", [], ["style.safetensors"]) == []
    assert tasks_of("image", "anything ref2v", [], []) == ["image"]


def test_adult_and_likeness_listings_are_left_out():
    assert blocked("FullNude", [])
    assert blocked("Someone Likeness", [])
    assert blocked("Pretty Style", ["nsfw"])
    assert not blocked("Minimax H3 Cinematic V2", ["movie", "style"])
    fetch = fake_fetch(
        hf_video=[hf("a/Turbo", 9000), hf("b/FullNude", 99999)],
        civitai_video=[
            civitai(1, "Clean Look", 5000),
            civitai(2, "Flagged", 8000, nsfw=True),
            civitai(3, "A Real Person", 8000, poi=True),
            civitai(4, "Explicit Previews", 8000, nsfwLevel=31),
            civitai(5, "R-rated Previews", 4000, nsfwLevel=7),
        ],
    )
    assert [x.id for x in fetch_listings(fetch)] == ["hf:a/Turbo", "civitai:1", "civitai:5"]


def test_listings_are_ranked_by_all_time_downloads_and_small_ones_dropped():
    fetch = fake_fetch(
        hf_video=[hf("a/Turbo", 9000, ["distillation"], ["x_ref2v_8step.safetensors"], likes=4)],
        hf_image=[hf("b/Image-Style", 20000), hf("c/Tiny-Style", 12)],
        civitai_video=[civitai(7, "Cine Look", 15000)],
    )
    found = fetch_listings(fetch)
    assert [x.id for x in found] == ["hf:b/Image-Style", "civitai:7", "hf:a/Turbo"]
    turbo = found[2]
    assert (turbo.source, turbo.author, turbo.name, turbo.base) == ("huggingface", "a", "Turbo", "video")  # fmt: skip
    assert (turbo.kind, turbo.tasks, turbo.likes) == ("speed", ["ref2va"], 4)
    assert (turbo.downloads, turbo.downloads_month, turbo.updated) == (9000, 4500, "2026-11-20")
    assert turbo.url == "https://huggingface.co/a/Turbo"
    cine = found[1]
    assert (cine.triggers, cine.size_mb, cine.files) == (["cinegrade"], 150, ["look.safetensors"])
    assert cine.url == "https://civitai.com/models/7"
    assert found[0].base == "image" and found[0].tasks == ["image"]


def test_a_noted_listing_is_fetched_even_outside_the_top_lists():
    one = {
        "https://huggingface.co/api/models/x/Small-Turbo": hf("x/Small-Turbo", 40),
        "https://civitai.com/api/v1/models/9": civitai(9, "Noted Look", 30, nsfwLevel=15),
    }
    found = fetch_listings(fake_fetch(single=one), keep={"hf:x/Small-Turbo", "civitai:9", "hf:gone/x"})  # fmt: skip
    # Kept under the download floor and despite explicit previews; the one taken down is skipped.
    assert sorted(x.id for x in found) == ["civitai:9", "hf:x/Small-Turbo"]


def test_refresh_writes_the_snapshot_and_notes_are_merged_on_read(tmp_path):
    snapshot, notes = tmp_path / "loras.json", tmp_path / "notes.json"
    notes.write_text(json.dumps({
        "_about": "not a listing",
        "hf:a/Turbo": {
            "kind": "speed", "tasks": ["ref2va"], "note": "Use the ref2v file.",
            "recipes": [{"file": "x_ref2v.safetensors", "task": "ref2va", "steps": 9,
                         "flow_shift": 6, "audio_flow_shift": 3, "alpha": 8}],
            "tested": {"on": "2026-11-29", "file": "x_ref2v.safetensors", "summary": "Faster.",
                       "baseline_s": 418, "lora_s": 84},
        },
    }))  # fmt: skip
    fetch = fake_fetch(hf_video=[hf("a/Turbo", 9000), hf("b/Other-Look", 3000)])
    refresh(fetch, snapshot, notes)
    raw = json.loads(snapshot.read_text())
    # The snapshot holds the listing only: what we know stays in the notes file.
    assert (
        raw["fetched_at"] and "recipes" not in raw["items"][0] and "tested" not in raw["items"][0]
    )
    cat = load_catalog(snapshot, notes)
    turbo, other = cat.items
    assert turbo.note == "Use the ref2v file." and turbo.tasks == ["ref2va"]
    assert (turbo.recipes[0].steps, turbo.recipes[0].alpha, turbo.recipes[0].strength) == (
        9,
        8,
        1.0,
    )
    assert turbo.tested.lora_s == 84
    assert other.recipes == [] and other.tested is None and other.kind == "look"


def test_search_filters():
    items = [
        Lora(id="hf:a/t", source="huggingface", name="Turbo", author="a", url="u", base="video",
             kind="speed", tasks=["ref2va"], tags=["distillation"]),
        Lora(id="hf:b/l", source="huggingface", name="Film Look", author="b", url="u", base="video",
             kind="look", triggers=["cinegrade"]),
        Lora(id="hf:c/i", source="huggingface", name="Image Turbo", author="c", url="u",
             base="image", kind="speed", tasks=["image"]),
    ]  # fmt: skip
    assert [x.id for x in search(items, base="video")] == ["hf:a/t", "hf:b/l"]
    assert [x.id for x in search(items, kind="speed")] == ["hf:a/t", "hf:c/i"]
    assert [x.id for x in search(items, task="ref2va")] == ["hf:a/t"]
    assert [x.id for x in search(items, q="turbo image")] == ["hf:c/i"]
    assert [x.id for x in search(items, q="CINEGRADE")] == ["hf:b/l"]
    assert search(items, tested=True) == []


def test_the_shipped_catalog_reads_and_its_notes_name_real_listings():
    cat = load_catalog()
    ids = {x.id for x in cat.items}
    assert cat.items and cat.fetched_at
    assert all(x.downloads >= y.downloads for x, y in zip(cat.items, cat.items[1:]))
    assert not [x.name for x in cat.items if blocked(x.name, x.tags)]
    assert set(loras.load_notes()) <= ids
    tested = [x for x in cat.items if x.tested]
    assert tested and all(x.tested.file in {r.file for r in x.recipes} for x in tested)


def test_api_lists_and_filters_the_catalog():
    with TestClient(create_app()) as client:
        body = client.get("/v1/loras").json()
        assert body["total"] == len(body["items"]) > 0 and body["kinds"]["speed"] > 0
        ref = client.get("/v1/loras", params={"task": "ref2va", "kind": "speed"}).json()
        assert ref["items"] and all("ref2va" in x["tasks"] and x["kind"] == "speed" for x in ref["items"])  # fmt: skip
        assert ref["total"] == body["total"]
        one = client.get(f"/v1/loras/{body['items'][0]['id']}")
        assert one.status_code == 200 and one.json()["id"] == body["items"][0]["id"]
        assert client.get("/v1/loras/hf:no/such").status_code == 404
        assert client.get("/v1/loras", params={"base": "audio"}).status_code == 422
        assert client.get("/v1/loras", params={"kind": "magic"}).status_code == 422

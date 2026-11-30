"""The LoRA gallery (docs/h3-loras.md): one shot rendered with each LoRA, and the choice."""

import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from drama_agent import lora_gallery
from drama_agent.api import create_app
from drama_agent.media import MediaStore
from drama_agent.videogen import (
    FixtureVideoClient,
    MCPHubVideoClient,
    VideoGenError,
    VideoLora,
    VideoReference,
)

from .test_episode_run import Studio, done, needs_ffmpeg

RESULTS = {
    "shot": "sh_01_02_05", "seed": 8, "baseline_steps": 14, "rendered_on": "2026-11-29",
    "baseline": {"status": "completed", "render_s": 120.0, "peak_gb": 41.5, "size": "512x896"},
    "samples": {
        "turbo8": {"repo": "lightx2v/Minimax-h3-Turbo", "file": "ref2v_8step.safetensors",
                   "alpha": 8, "strength": 1.0, "steps": 9, "flow_shift": 6,
                   "audio_flow_shift": 3, "set_s": 33, "size_mb": 1384,
                   "first": {"status": "completed", "render_s": 85.1, "peak_gb": 66.3},
                   "second": {"status": "completed", "render_s": 84.3, "peak_gb": 50.9}},
        "realism": {"repo": "fal/MiniMax-H3-Realism-People-LoRA", "file": "people.safetensors",
                    "strength": 1.0, "steps": 14, "trigger": "r34l1sm",
                    "error": "the server refused to load it"},
    },
}  # fmt: skip


@pytest.fixture
def rendered(tmp_path):
    """A folder as the render script leaves it: results.json, a baseline and one sample."""
    src = tmp_path / "rendered"
    src.mkdir()
    (src / "results.json").write_text(json.dumps(RESULTS))
    (src / "base14.mp4").write_bytes(b"not really an mp4")
    (src / "turbo8.mp4").write_bytes(b"not really an mp4 either")
    return src


def test_import_reads_the_samples_and_keeps_the_steady_numbers(rendered, tmp_path):
    media = tmp_path / "media"
    g = lora_gallery.import_samples(rendered, media, about="One shot.")
    assert (g.shot, g.size, g.seed, g.about) == ("sh_01_02_05", "512x896", 8, "One shot.")
    assert (g.baseline.file, g.baseline.steps, g.baseline.render_s) == ("base14.mp4", 14, 120.0)
    turbo, realism = g.samples
    assert (turbo.key, turbo.lora_id, turbo.file) == ("turbo8", "hf:lightx2v/Minimax-h3-Turbo", "turbo8.mp4")  # fmt: skip
    # The second render: past the memory spike that follows loading a LoRA.
    assert (turbo.render_s, turbo.peak_gb, turbo.set_s) == (84.3, 50.9, 33)
    assert (turbo.steps, turbo.flow_shift, turbo.audio_flow_shift, turbo.alpha) == (9, 6, 3, 8)
    assert realism.file == "" and realism.error == "the server refused to load it"
    assert realism.trigger == "r34l1sm"
    assert (media / "lora-gallery" / "turbo8.mp4").is_file()
    assert lora_gallery.load_gallery(media) == g
    assert lora_gallery.load_gallery(tmp_path / "nothing") == lora_gallery.Gallery()


def test_the_choice_is_a_rendered_sample_or_nothing(rendered, tmp_path):
    media = tmp_path / "media"
    lora_gallery.import_samples(rendered, media)
    assert lora_gallery.selected(media) is None
    assert lora_gallery.select(media, "turbo8") == "turbo8"
    assert lora_gallery.selected(media) == "turbo8"
    assert lora_gallery.video_lora(media, "turbo8") == VideoLora(
        name="turbo8", strength=1.0, steps=9, flow_shift=6, audio_flow_shift=3)  # fmt: skip
    assert lora_gallery.video_lora(media, "realism").trigger == "r34l1sm"
    assert lora_gallery.video_lora(media, "gone") is None
    with pytest.raises(KeyError):
        lora_gallery.select(media, "gone")
    with pytest.raises(ValueError, match="no rendered sample"):
        lora_gallery.select(media, "realism")
    assert lora_gallery.selected(media) == "turbo8"
    lora_gallery.select(media, None)
    assert lora_gallery.selected(media) is None
    # A choice whose sample left the gallery no longer counts.
    lora_gallery.select(media, "turbo8")
    lora_gallery.save_gallery(media, lora_gallery.Gallery(shot="other"))
    assert lora_gallery.selected(media) is None


def test_api_shows_the_gallery_and_takes_the_choice(rendered, tmp_path):
    media = MediaStore(tmp_path / "media")
    lora_gallery.import_samples(rendered, media.root, about="One shot.")
    video = FixtureVideoClient()
    with TestClient(create_app(media=media, video_client=video)) as client:
        g = client.get("/v1/lora-gallery").json()
        assert g["about"] == "One shot." and g["selected"] is None
        assert g["baseline"]["url"] == "/v1/lora-gallery/files/base14.mp4"
        turbo, realism = g["samples"]
        # The catalog's listing names it; the fixture route offers any LoRA.
        assert (turbo["name"], turbo["author"], turbo["kind"]) == ("Minimax-h3-Turbo", "lightx2v", "speed")  # fmt: skip
        assert turbo["available"] and not turbo["selected"]
        assert not realism["available"] and realism["error"]
        assert client.get(turbo["url"]).content == b"not really an mp4 either"
        assert client.get("/v1/lora-gallery/files/index.json").status_code == 404
        assert client.get("/v1/lora-gallery/files/..%2Fsecret.mp4").status_code == 404

        chosen = client.put("/v1/lora-gallery/selection", json={"key": "turbo8"}).json()
        assert chosen["selected"] == "turbo8" and chosen["samples"][0]["selected"]
        assert client.put("/v1/lora-gallery/selection", json={"key": "gone"}).status_code == 404
        assert client.put("/v1/lora-gallery/selection", json={"key": "realism"}).status_code == 409
        assert client.get("/v1/lora-gallery").json()["selected"] == "turbo8"
        assert client.put("/v1/lora-gallery/selection", json={"key": None}).json()["selected"] is None  # fmt: skip

        # A route that doesn't offer it: not available, and it can't be chosen.
        video.loras = []
        assert not client.get("/v1/lora-gallery").json()["samples"][0]["available"]
        r = client.put("/v1/lora-gallery/selection", json={"key": "turbo8"})
        assert r.status_code == 409 and "does not offer turbo8" in r.json()["detail"]
        assert client.get("/v1/lora-gallery").json()["selected"] is None


def test_an_empty_gallery_is_served(tmp_path):
    with TestClient(create_app(media=MediaStore(tmp_path))) as client:
        g = client.get("/v1/lora-gallery").json()
        assert g["baseline"] is None and g["samples"] == [] and g["selected"] is None


def mcphub(loras, seen):
    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.path == "/api/v3/gpu-videos/models":
            return httpx.Response(200, json={"models": [
                {"name": "other", "loras": ["nope"]},
                {"name": "minimax-h3-ref2va", **({"loras": loras} if loras is not None else {})},
            ]})  # fmt: skip
        if req.method == "POST":
            return httpx.Response(202, json={"id": "job1", "status": "queued"})
        return httpx.Response(200, json={"id": "job1", "status": "failed", "last_message": "x"})

    return MCPHubVideoClient("mcp_key", base_url="https://api.test", steps=14, poll_s=0,
                             transport=httpx.MockTransport(handle))  # fmt: skip


def test_a_lora_rides_with_the_job_only_when_the_route_offers_it():
    turbo = VideoLora("turbo8", strength=0.8, steps=9, flow_shift=6, audio_flow_shift=3)
    client = mcphub(["turbo8"], seen := [])
    body = client.with_lora(client.body("[Shot 1] She waits.", 4, "9:16", []), turbo)
    assert body["loras"] == [{"name": "turbo8", "scale": 0.8}]
    # Its own steps and shifts replace the client's.
    assert (body["num_inference_steps"], body["flow_shift"], body["audio_flow_shift"]) == (9, 6, 3)
    assert body["prompt"] == "[Shot 1] She waits."
    look = VideoLora("realism", trigger="r34l1sm")
    body = client.with_lora(client.body("[Shot 1] She waits.", 4, "9:16", []), look)
    assert body["prompt"] == "r34l1sm, [Shot 1] She waits." and body["num_inference_steps"] == 14
    assert "flow_shift" not in body
    assert asyncio.run(client.offered_loras()) == ["turbo8"]

    refs = [VideoReference("a.png", b"\x89PNG", "image/png")]
    with pytest.raises(VideoGenError, match="job failed"):  # sent: the route knows it
        asyncio.run(client.generate("p", 4, "9:16", refs, lora=turbo))
    sent = json.loads(next(r for r in seen if r.method == "POST").content)
    assert sent["loras"] == [{"name": "turbo8", "scale": 0.8}] and sent["num_inference_steps"] == 9

    # A route without LoRA support would drop the field and render at the LoRA's few steps.
    for offered in (None, [], ["other"]):
        client = mcphub(offered, seen := [])
        with pytest.raises(VideoGenError, match="does not offer the LoRA 'turbo8'"):
            asyncio.run(client.generate("p", 4, "9:16", refs, lora=turbo))
        assert not [r for r in seen if r.method == "POST"]


@needs_ffmpeg
def test_new_clips_are_rendered_with_the_chosen_lora(rendered, tmp_path):
    with Studio(tmp_path / "media") as s:
        lora_gallery.import_samples(rendered, s.media.root)
        assert s.http.put("/v1/lora-gallery/selection", json={"key": "turbo8"}).status_code == 200
        s.start(render=True, assemble=False)
        run = s.wait(done, what="the run finishing")
        assert s.video.calls and all(c["lora"] == "turbo8" for c in s.video.calls)
        assert all(c["lora"] == "turbo8" for x in run["shots"] for c in x["clips"])
        # No LoRA chosen: the next take goes without, and says so.
        s.http.put("/v1/lora-gallery/selection", json={"key": None})
        shot = run["shots"][0]["shot_id"]
        r = s.http.post(f"/v1/drama-packages/{s.pid}/clips/{shot}", json={})
        assert r.status_code == 202 and r.json()[0]["lora"] is None
        s.wait(lambda run: all(c["status"] not in ("pending", "rendering")
                               for x in run["shots"] for c in x["clips"]), what="the render")  # fmt: skip
        assert "lora" not in s.video.calls[-1]

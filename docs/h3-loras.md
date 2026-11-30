# LoRAs: the gallery and the catalog

A LoRA is a small add-on file that changes how a model draws or renders without replacing
it: fewer steps (speed), a look, a character, a kind of motion. The community has published
hundreds for MiniMax-H3 (video) and a few dozen for MiniMax-H3-Image.

The **LoRAs** section of the app (`#loras`) has two parts:

- **Compare (the gallery).** One of our own shots rendered without a LoRA and with each of
  a shortlist, side by side, with the same prompt, pictures and seed. **Choose** picks the
  one new clips are rendered with.
- **Catalog.** What the community has published, most downloaded first, with what we know
  about running each.

| | |
| --- | --- |
| Gallery | `GET /v1/lora-gallery`, `PUT /v1/lora-gallery/selection` (`{"key": "turbo8"}`, or `null` for none); `lora_gallery.py` |
| Catalog | `GET /v1/loras` (`base`, `kind`, `task`, `q`, `tested`), `GET /v1/loras/{id}`; `loras.py` |
| Commands | `python -m drama_agent.lora_gallery import <folder>`, `... show`; `python -m drama_agent.loras refresh`, `... list` |
| Page | `web/loras.js` |

## The gallery

The gallery's clips are our own renders, so they live with the other media, in
`lora-gallery/` under the media folder, beside `index.json` (what was rendered and how) and
`selection.json` (the choice). Each sample has a **key** (`turbo8`): the name the video
route knows the LoRA by.

A card shows the clip, the settings it was rendered with (steps, shifts, strength, trigger
word), and what it cost: render time against the no-LoRA clip, peak GPU memory, and how
long the server took to load it. **Play all together** starts every clip from its beginning,
silent, so the pictures can be compared; a clip's own controls give its sound.

**Samples are rendered on the video server directly**, not through the app: setting a LoRA
is a server call MCPHub does not forward. The render script writes a folder with
`results.json`, a baseline clip and one clip per key, and `lora_gallery import` brings it in
(replacing the gallery). A sample that could not be rendered is listed with the reason.

### Choosing one

The choice is recorded on every clip queued after it (`ShotClip.lora`, shown in the take's
caption), and the clip's job carries it: `loras: [{name, scale}]`, with the sample's own
steps and shifts in place of the usual ones and its trigger word first in the prompt
(`videogen.VideoLora`).

**A LoRA can be chosen only when the video route offers it by name** (`loras` in the route's
`GET /models` entry). A route that doesn't know the field would drop it and render without
the LoRA at the LoRA's few steps, so draper checks first and refuses. MCPHub's route offers
`turbo8`, `turbo4`, `realism` and `closeup` (since 2026-11-29); see
[What it takes to use one](#what-it-takes-to-use-one).

## The catalog: two files

Both are in `src/drama_agent/catalogs/`.

- **`h3_loras.json`, the listing.** A snapshot of what Hugging Face and Civitai list for the
  two models: name, author, link, downloads, likes, license, tags, trigger words, file names.
  It is generated, never edited by hand:

  ```bash
  uv run python -m drama_agent.loras refresh
  ```

  The app reads the snapshot and never fetches by itself. The request carries no account,
  key or contact detail; both listings are public.

- **`h3_lora_notes.json`, what we know.** Written by hand, keyed by catalog id
  (`hf:<owner>/<repo>` or `civitai:<model id>`): the file and settings to use for a task
  (`recipes`), a note, and what a run on our own server showed (`tested`). A note's `kind`
  and `tasks` replace the guessed ones. Write only what a model card, the server's
  documentation or our own test states, and say which in `source`.

A listing named in the notes is always fetched, even when it is outside the top lists.

## What gets listed

- The 40 most downloaded LoRAs of each source and each model, with at least 1,000 downloads
  all-time. Downloads are all-time on both sources; Hugging Face's last-month count is kept
  beside it.
- **Left out:** adult content and LoRAs made to reproduce a real person
  ([content-safety-and-likeness.md](content-safety-and-likeness.md)). On Civitai that is the
  listing's own flags (adult, real person, minor) and preview pictures rated X or above; on
  both sources, a short list of words in the name and tags.
- **Kind** (speed, look, character, motion, camera, effect, tool, other) and **task**
  (reference, first frame, text) are guessed from the name, tags and file names. They are a
  filter, not a fact: a note overrides them.

Most video LoRAs were trained for first-frame requests. Draper renders with
reference-to-video, so the **Made for reference-to-video** filter is the one that matters:
a first-frame file is not expected to work on a reference server.

## What it takes to use one

Read from the servers' code and tested on the Ref2VA server on 2026-11-29 and 30.

- **In SGLang a LoRA is a server setting, not a job field.** The video server (SGLang's
  diffusion runtime) takes it at start (`--lora-path`) or while running
  (`POST /v1/set_lora`, `/v1/unmerge_lora_weights`, `GET /v1/list_loras`), for every caller
  at once. Our server now also takes one per job (below).
- **The file has to be on the server.** The server is offline: the file goes into its model
  cache first.
- **One LoRA is active at a time in `dynamic` mode**, for the whole server. `set_lora` takes
  lists, but several active together needs `merge` mode, which we have not run.
- **On SGLang as shipped, setting one costs time and memory, every time.** 25 to 122 s, and
  during the call the whole video model is loaded onto each GPU, 76 to 79 GB of 81.5. When
  that ran out of memory the server was broken until restarted. Our server is patched: a
  switch takes under a second. See the next section.
- **Running with one costs little.** A LoRA adds 3 to 7 GB at peak; a look LoRA at the same
  14 steps renders about 2% slower.

### Why switching broke the server, and the fix

On 2026-11-29 a second `set_lora` answered HTTP 500 and the route could not render until the
server was restarted. On 2026-11-30 we reproduced it with the server's log kept, and read
the code (SGLang's diffusion runtime at commit `2511743bd7`).

**The cause is GPU memory, in three steps:**

1. **Every `set_lora` loads the whole video model onto the GPUs.** Normally the server
   streams the model's layers through the GPU a few at a time. `set_lora` turns that off
   first, which puts all of it there at once: about 29 GB more on each GPU, to within 2 to
   5 GB of full. (`LoRAPipeline._temporarily_disable_offload`, even in `dynamic` mode, which
   does not touch the model's weights.)
2. **A loaded LoRA is never unloaded.** `unmerge_lora_weights` only turns it off; the server
   has no call that removes one. Each LoRA loaded under a new name stays on both GPUs: about
   1.3 GB for a turbo file, 0.1 to 0.2 GB for a small look file. So the room left for
   step 1 shrinks with every new name. Measured peak during `set_lora`, one GPU: 76.2 GB
   with the first LoRA, 79.8 GB with the fifth, out of memory on the sixth.
3. **Running out of memory there is not cleaned up.** The load that fails is
   `disable_offload()` -> `load_all_layers()`, which runs after the streaming hooks were
   removed and before the code that would put them back. The server is left with part of
   the model on the GPU and no streaming: the next render runs out of memory, the one after
   fails with `mat2 must be a matrix, got 1-D tensor` (a layer still holding its
   one-element stand-in). Only a restart fixes it, about 3 minutes.

The first incident fits: the turbo file was already loaded under two names (an earlier test
and the gallery run) when a third file of the same size was set.

**Fixed on the server (2026-11-30),** with three changes to SGLang's code (gpu-infra,
`ref2va.patch` and `docs/h100-087-minimax-h3.md`):

1. **A failed model load rolls back.** Running out of memory now answers with an error and
   the server keeps rendering. Checked by forcing it: the next plain render was
   byte-identical.
2. **A dynamic LoRA no longer loads the model.** Switching takes under a second and adds no
   memory peak (it was 25 to 40 s and 76 to 79 GB).
3. **A job names its own LoRA.** The server applies it right before that job and turns it
   off before the next job that names none, so two callers cannot get each other's.

Seven jobs queued at once (plain, turbo 8-step, realism, plain, turbo 4-step, a bad file
name, plain) each came out byte-identical to the same request on the unpatched server; the
bad one failed alone.

On an unpatched server, the way to switch safely is to load every LoRA under one
`lora_nickname`: a new file then replaces the old one and memory stops growing (seven
switches peaked at 78.4 GB and stayed there), with about 3 GB to spare.

**A second, separate failure:** `lightx2v/Minimax-H3-Turbo-Fusion` cannot be loaded on this
build. Its file carries three alpha values for a fused layer and the server expects one
(`a Tensor with 3 elements cannot be converted to Scalar`). That one is harmless: the call
answers 500 and the server keeps rendering normally.

### From the gallery to a render

A chosen LoRA reaches the server in three steps, and each is built:

| Step | Where | State |
| --- | --- | --- |
| The clip's job carries `loras: [{name, scale}]` with the sample's steps, shifts and trigger word | draper (`videogen.VideoLora`) | in place |
| The name is checked against the offered list and mapped to a file | MCPHub (amber, `H100_VIDEO_LORAS`; `loras` in `GET /models`) | deployed 2026-11-29 |
| The file is applied to that job only | the video server (`diffusers_kwargs.lora`) | **live**, as a hand patch on the running server; not yet in an image |

The gallery's keys (`turbo8`, `turbo4`, `realism`, `closeup`) are the names MCPHub offers.
Checked end to end on 2026-11-29: draper's client rendered the gallery's shot through MCPHub
with `turbo4`, with `realism` and then with no LoRA, and each clip was byte-identical to the
one rendered on the server directly.

### The ones we ran

One 4 s shot at 512x896, same prompt, pictures and seed; each LoRA at strength 1.0, in
`dynamic` mode. Times and memory are from a second render, after the spike that follows
setting a LoRA (about 66 GB on the first render). The clips are in the gallery.

| | Steps | Render | Peak GPU memory | Settings |
| --- | --- | --- | --- | --- |
| No LoRA, server default | 50 | 418 s | 43 GB | |
| No LoRA, draper's default | 14 | 120 s | 41.6 GB | |
| `lightx2v/Minimax-h3-Turbo`, 8-step ref2v file | 8 | 86 s | 49 GB | alpha 8, `num_inference_steps` 9, `flow_shift` 6, `audio_flow_shift` 3 |
| `lightx2v/Minimax-h3-Turbo`, 4-step ref2v file | 4 | 48 s | 48 GB | alpha 8, `num_inference_steps` 5, shifts 6 / 3 |
| `fal/MiniMax-H3-Realism-People-LoRA` | 14 | 124 s | 44.5 GB | trigger `r34l1sm` |
| `prithivMLmods/MiniMax-H3-Facial-Realism-CloseUp` | 14 | 124 s | 48 GB | trigger `Facial Realism` |

- **Every clip is repeatable:** the same bytes on a second render, and again after a server
  restart.
- **Speed.** Against draper's 14 steps the 8-step file saves about 30% and the 4-step file
  60%. The 50-step row is why the model cards promise five-fold or more:
  [render-speed.md](render-speed.md) already found 14 and 10 plain steps indistinguishable
  from 50 at this size, and time is linear in the steps.
- **Look.** All four clips hold the lead's face, the room and the two-cut staging. The
  realism LoRA framed the first cut tighter. Which is better is for the eye, in the
  gallery; one shot is not a verdict.
- **Not compared:** a plain 8-step or 4-step render, which would show what a turbo file adds
  beyond fewer steps; strength 0.7 for the realism LoRA (what SGLang's cookbook suggests);
  full-size 768x1344.

### Not rendered

- **`lightx2v/Minimax-H3-Turbo-Fusion`** (8-step, lite): this server build cannot read the
  file (see above).
- **Pika H3 Flex** needs its own six-step sampling schedule, which this server does not
  have.
- **The Civitai cinematic LoRA** needs a Civitai login to download.

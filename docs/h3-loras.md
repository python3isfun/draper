# The LoRA catalog

A LoRA is a small add-on file that changes how a model draws or renders without replacing
it: fewer steps (speed), a look, a character, a kind of motion. The community has published
hundreds for MiniMax-H3 (video) and a few dozen for MiniMax-H3-Image. The catalog lists the
popular ones and records what we know about running them.

It is a reference. Draper does not load a LoRA: see [What it takes to use one](#what-it-takes-to-use-one).

| | |
| --- | --- |
| Page | the **LoRAs** section of the app (`#loras`) |
| API | `GET /v1/loras` (`base`, `kind`, `task`, `q`, `tested`), `GET /v1/loras/{id}` |
| Command | `python -m drama_agent.loras list [--base video] [--kind speed] [--task ref2va]` |
| Code | `src/drama_agent/loras.py`, `api/loras.py`, `web/loras.js` |

## Two files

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

Read from the servers' code and tested on the Ref2VA server on 2026-11-29.

- **A LoRA is a server setting, not a job field.** The video server (SGLang's diffusion
  runtime) takes it at start (`--lora-path`) or while running (`POST /v1/set_lora`,
  `/v1/unmerge_lora_weights`, `GET /v1/list_loras`). A job has no LoRA field, MCPHub forwards
  none, and the setting applies to every caller of the shared server.
- **The file has to be on the server.** The server is offline: the file goes into its model
  cache first.
- **Several can be loaded and several can be active together** (`set_lora` takes lists), but
  one combination at a time for the whole server.
- **Setting one costs time and memory once.** 40 to 110 s, and each GPU fills to 77-79 GB of
  81.5 until the first render ends. A small first job clears it; a large one could run out
  of memory.
- **Running with one costs little.** The turbo LoRA added about 5.6 GB at peak and nothing
  measurable per step.

### The one we ran

`lightx2v/Minimax-h3-Turbo`, file `minimax_h3_ref2v_turbo_8step_v1.1_768p_bf16.safetensors`,
strength 1.0, alpha 8, `num_inference_steps` 9 (8 evaluations), `flow_shift` 6,
`audio_flow_shift` 3. One 4 s shot at 512x896, same prompt, pictures and seed:

| | 50 steps (server default) | 14 steps (draper's default) | Turbo, 8 steps |
| --- | --- | --- | --- |
| Render | 418 s | about 128 s | 84 s |
| Peak GPU memory | 43 GB | not recorded | 48.6 GB (66-68 GB on the first render after setting it) |
| Speech | the scripted line | the scripted line | the same |

The 14-step figure is draper's own take of the same shot the day before, not a render of
this test. Against it the turbo LoRA saves about a third, not the five-fold the 50-step
column suggests: [render-speed.md](render-speed.md) already found 14 and 10 plain steps
indistinguishable from 50 at this size, and time is linear in the steps.

The lead's face and the room matched the 50-step clip; the second cut was staged
differently. One shot does not show whether that is the LoRA or the step count, and the
test did not include a plain 8-step render, which is the comparison that would show what
the LoRA itself adds. Full-size 768x1344 was not run.

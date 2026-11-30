// LoRAs (docs/h3-loras.md), at "#loras". Two parts:
// - the gallery: one of our shots rendered without a LoRA and with each of a shortlist, side
//   by side, to choose the one new clips are rendered with;
// - the catalog: popular community LoRAs for the H3 video and image models, most downloaded
//   first, with what we know about running each.

const loras = { data: null, gallery: null, error: "", galleryError: "", wired: false, timer: null };

const LORA_KINDS = {
  speed: "Speed", look: "Look", character: "Character", motion: "Motion", camera: "Camera",
  effect: "Effect", tool: "Tool", other: "Other",
};
const LORA_TASKS = { ref2va: "reference", fl2va: "first frame", t2va: "text", image: "image" };

function loraCount(n) {
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `${Math.round(n / 1e3)}k`;
  return String(n);
}

function loraQuery() {
  const p = new URLSearchParams();
  const q = $("#lora-q").value.trim();
  if (q) p.set("q", q);
  if ($("#lora-base").value) p.set("base", $("#lora-base").value);
  if ($("#lora-kind").value) p.set("kind", $("#lora-kind").value);
  if ($("#lora-ref2va").checked) p.set("task", "ref2va");
  if ($("#lora-tested").checked) p.set("tested", "true");
  return p.toString();
}

async function loadLoras() {
  try {
    loras.data = await api(`/v1/loras?${loraQuery()}`);
    loras.error = "";
  } catch (e) {
    loras.error = e.message;
  }
  if (document.body.dataset.mode === "loras") renderLoras();
}

async function loadLoraGallery() {
  try {
    loras.gallery = await api("/v1/lora-gallery");
    loras.galleryError = "";
  } catch (e) {
    loras.galleryError = e.message;
  }
  if (document.body.dataset.mode === "loras") renderLoras();
}

async function chooseLora(key, btn) {
  btn.disabled = true;
  try {
    loras.gallery = await api("/v1/lora-gallery/selection", { method: "PUT", body: JSON.stringify({ key }) });
    loras.galleryError = "";
  } catch (e) {
    loras.galleryError = e.message;
  }
  renderLoras();
}

// Every clip from its start, together and silent: the comparison is the picture. A clip's
// own controls give its sound.
function playLorasTogether() {
  for (const v of document.querySelectorAll(".lora-clip video")) {
    v.muted = true;
    v.currentTime = 0;
    v.play().catch(() => {});
  }
}

function loraClip(r, label) {
  return h("div", { class: "lora-clip" },
    r.url ? h("video", { src: r.url, poster: r.poster_url, controls: true, loop: true, playsinline: true, preload: "none", "aria-label": label })
      : h("div", { class: "lora-clip-none" }, "No clip"));
}

function loraSpeed(r, base) {
  if (!r.render_s) return null;
  const vs = base?.render_s && r !== base
    ? ` (${r.render_s < base.render_s ? `${Math.round((1 - r.render_s / base.render_s) * 100)}% faster` : `${Math.round((r.render_s / base.render_s - 1) * 100)}% slower`})`
    : "";
  return `${Math.round(r.render_s)} s to render${vs}`;
}

function loraGalleryCard(s, g) {
  const settings = [
    s.steps != null ? `${s.steps} steps` : null,
    s.flow_shift != null ? `shifts ${s.flow_shift} / ${s.audio_flow_shift ?? "default"}` : null,
    `strength ${s.strength}`,
    s.trigger ? `"${s.trigger}" first in the prompt` : null,
  ].filter(Boolean).join(" · ");
  const facts = [loraSpeed(s, g.baseline), s.peak_gb ? `${s.peak_gb} GB GPU memory at peak` : null, s.set_s ? `${Math.round(s.set_s)} s to load` : null].filter(Boolean);
  return h("div", { class: `lora-card${s.selected ? " selected" : ""}` },
    loraClip(s, `${s.name} sample`),
    h("div", { class: "lora-card-body" },
      h("div", { class: "lora-card-name" }, s.listing_url ? h("a", { href: s.listing_url, target: "_blank", rel: "noopener noreferrer" }, s.name) : s.name),
      h("div", { class: "hint" }, [s.author, LORA_KINDS[s.kind] || s.kind].filter(Boolean).join(" · ")),
      s.error ? h("p", { class: "small lora-card-error" }, s.error) : [
        h("div", { class: "small" }, settings),
        facts.map((f) => h("div", { class: "hint" }, f))],
      h("div", { class: "hint lora-files" }, s.lora_file),
      s.selected ? h("span", { class: "chip ok" }, "Chosen for new clips")
        : s.error ? null
          : s.available ? h("button", { type: "button", class: "btn small primary", onclick: (e) => chooseLora(s.key, e.currentTarget) }, "Choose")
            : h("div", { class: "hint" }, h("button", { type: "button", class: "btn small", disabled: true }, "Choose"), " Not offered by the video route yet.")));
}

function loraGallery() {
  const g = loras.gallery;
  if (!g) return loras.galleryError ? h("div", { class: "card" }, h("h2", {}, "Compare"), h("p", { class: "form-error" }, loras.galleryError)) : null;
  if (!g.baseline && !g.samples.length) {
    return h("div", { class: "card" }, h("h2", {}, "Compare"),
      h("p", { class: "hint" }, "No samples yet: `python -m drama_agent.lora_gallery import <folder>` brings in a folder of rendered ones."));
  }
  const none = !g.selected;
  return h("div", { class: "card" },
    h("div", { class: "section-head" },
      h("h2", {}, "Compare"),
      h("button", { type: "button", class: "btn small", onclick: playLorasTogether }, "Play all together")),
    h("p", { class: "hint" }, `${g.about} ${g.size}, rendered ${g.rendered_on}. New clips are rendered with the one chosen here.`),
    loras.galleryError ? h("p", { class: "form-error" }, loras.galleryError) : null,
    g.route_error ? h("p", { class: "form-error" }, g.route_error) : null,
    h("div", { class: "lora-gallery" },
      g.baseline ? h("div", { class: `lora-card${none ? " selected" : ""}` },
        loraClip(g.baseline, "Sample without a LoRA"),
        h("div", { class: "lora-card-body" },
          h("div", { class: "lora-card-name" }, "No LoRA"),
          h("div", { class: "hint" }, "The model as it is"),
          h("div", { class: "small" }, g.baseline.steps != null ? `${g.baseline.steps} steps` : "the default steps"),
          [loraSpeed(g.baseline, null), g.baseline.peak_gb ? `${g.baseline.peak_gb} GB GPU memory at peak` : null].filter(Boolean).map((f) => h("div", { class: "hint" }, f)),
          none ? h("span", { class: "chip ok" }, "Chosen for new clips")
            : h("button", { type: "button", class: "btn small", onclick: (e) => chooseLora(null, e.currentTarget) }, "Choose"))) : null,
      g.samples.map((s) => loraGalleryCard(s, g))));
}

function wireLoras() {
  if (loras.wired) return;
  loras.wired = true;
  $("#lora-q").addEventListener("input", () => {
    clearTimeout(loras.timer);
    loras.timer = setTimeout(loadLoras, 200);
  });
  for (const id of ["#lora-base", "#lora-kind", "#lora-ref2va", "#lora-tested"]) {
    $(id).addEventListener("change", loadLoras);
  }
}

async function lorasRoute() {
  setMode("loras");
  wireLoras();
  if (!loras.data) {
    $("#main").replaceChildren(h("div", { class: "card placeholder" }, h("h2", {}, "LoRAs"), h("p", { class: "hint" }, "Loading…")));
  }
  await Promise.all([loadLoras(), loadLoraGallery()]);
}

function loraRecipe(r) {
  const parts = [
    r.steps != null ? `num_inference_steps ${r.steps}` : "the default steps",
    r.flow_shift != null ? `flow_shift ${r.flow_shift}` : null,
    r.audio_flow_shift != null ? `audio_flow_shift ${r.audio_flow_shift}` : null,
    `strength ${r.strength}`,
    r.alpha != null ? `alpha ${r.alpha}` : null,
    r.trigger ? `"${r.trigger}" in the prompt` : null,
  ].filter(Boolean);
  return h("li", {},
    h("span", { class: "chip info" }, LORA_TASKS[r.task] || r.task), " ",
    r.file ? h("code", {}, r.file) : null,
    h("div", { class: "small" }, parts.join(", ")),
    r.source ? h("div", { class: "hint" }, r.source) : null);
}

function loraTested(t) {
  const speed = t.baseline_s && t.lora_s
    ? `${t.lora_s} s against ${t.baseline_s} s without it`
    : null;
  const memory = t.peak_gb && t.baseline_peak_gb
    ? `peak GPU memory ${t.peak_gb} GB against ${t.baseline_peak_gb} GB`
    : null;
  return h("div", { class: "lora-tested" },
    h("strong", {}, `Run on our server, ${t.on}`),
    h("div", { class: "small" }, [speed, memory].filter(Boolean).join("; ")),
    h("p", { class: "small" }, t.summary),
    h("div", { class: "hint" }, h("code", {}, t.file)));
}

function loraRow(x) {
  const more = x.note || x.recipes.length || x.tested || x.files.length;
  return h("tr", {},
    h("td", {},
      h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.name),
      h("div", { class: "hint" }, `${x.author} · ${x.source === "civitai" ? "Civitai" : "Hugging Face"}${x.updated ? ` · ${x.updated}` : ""}`),
      more ? h("details", { class: "call-details" },
        h("summary", {}, x.tested ? "Our test, settings and files" : x.recipes.length ? "Settings and files" : "Files"),
        x.note ? h("p", { class: "small" }, x.note) : null,
        x.tested ? loraTested(x.tested) : null,
        x.recipes.length ? h("ul", { class: "lora-recipes" }, x.recipes.map(loraRecipe)) : null,
        x.files.length ? h("div", { class: "hint lora-files" }, x.files.join(" · ")) : null) : null),
    h("td", {}, h("span", { class: `chip ${x.kind === "speed" ? "accent" : x.kind === "look" ? "ok" : ""}` }, LORA_KINDS[x.kind] || x.kind),
      x.tested ? h("span", { class: "chip ok" }, "tested") : null),
    h("td", {}, x.base === "image" ? "Image" : "Video",
      x.base === "video" && x.tasks.length ? h("div", { class: "hint" }, x.tasks.map((t) => LORA_TASKS[t] || t).join(", ")) : null),
    h("td", { class: "mono", title: x.downloads_month != null ? `${x.downloads_month.toLocaleString()} in the last month` : "" }, loraCount(x.downloads)),
    h("td", { class: "mono" }, loraCount(x.likes)),
    h("td", { class: "small" }, x.triggers.length ? x.triggers.map((w) => h("code", { class: "lora-trigger" }, w)) : null,
      x.size_mb ? h("div", { class: "hint" }, `${x.size_mb} MB`) : null,
      x.license ? h("div", { class: "hint" }, x.license) : null));
}

function renderLoras() {
  const d = loras.data;
  if (!d) {
    $("#main").replaceChildren(loraGallery(), h("div", { class: "card placeholder" }, h("h2", {}, "LoRAs"), h("p", { class: loras.error ? "form-error" : "hint" }, loras.error || "Loading…")));
    return;
  }
  // The kinds the whole catalog has, for the filter (kept across redraws).
  const kind = $("#lora-kind");
  if (kind.options.length === 1) {
    for (const k of Object.keys(LORA_KINDS)) {
      if (d.kinds[k]) kind.append(h("option", { value: k }, `${LORA_KINDS[k]} (${d.kinds[k]})`));
    }
  }
  // Open rows stay open through a filter change.
  const open = new Set([...document.querySelectorAll("#main details[open]")].map((el) => el.closest("tr")?.dataset.id));
  const rows = d.items.map((x) => {
    const tr = loraRow(x);
    tr.dataset.id = x.id;
    if (open.has(x.id)) tr.querySelector("details")?.setAttribute("open", "");
    return tr;
  });
  $("#main").replaceChildren(
    loraGallery(),
    h("div", { class: "card" },
      h("h2", {}, "Catalog"),
      h("p", { class: "hint" },
        d.total ? `${d.items.length} of ${d.total} listings, most downloaded first. Listed ${d.fetched_at ? d.fetched_at.slice(0, 10) : "never"} from Hugging Face and Civitai; adult content and real-person likenesses are left out. Downloads are all-time.`
          : "The catalog is empty: run `python -m drama_agent.loras refresh`."),
      loras.error ? h("p", { class: "form-error" }, loras.error) : null,
      d.items.length ? h("div", { class: "table-wrap" },
        h("table", { class: "lora-table" },
          h("thead", {}, h("tr", {}, ["LoRA", "Kind", "For", "Downloads", "Likes", "Trigger words, license"].map((t) => h("th", {}, t)))),
          h("tbody", {}, rows)))
        : d.total ? h("p", { class: "hint" }, "Nothing matches these filters.") : null));
}

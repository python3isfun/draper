// The LoRA catalog (docs/h3-loras.md): popular community LoRAs for the H3 video and image
// models, most downloaded first, with what we know about running each. "#loras" opens it.
// A reference only: nothing here loads a LoRA.

const loras = { data: null, error: "", wired: false, timer: null };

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
  await loadLoras();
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
    ? `${t.lora_s} s against ${t.baseline_s} s at the server's default steps`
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
    $("#main").replaceChildren(h("div", { class: "card placeholder" }, h("h2", {}, "LoRAs"), h("p", { class: "form-error" }, loras.error || "Loading…")));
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
    h("div", { class: "card" },
      h("h2", {}, "LoRAs"),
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

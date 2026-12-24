// Burrow Splitter page. Python (burrow_splitter_gui.py) owns the state and calls ui.render(state).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let S = null;

const COLOURS = { "#3ef0ff": "Cyan", "#ff4fd8": "Pink", "#ffb347": "Amber", "#7dff6a": "Lime", "#000000": "Black" };
$("skin").innerHTML = Object.entries(BurrowUI.SKINS).map(([id, name]) => `<option value="${id}">${name}</option>`).join("");
$("colours").innerHTML = Object.entries(COLOURS).map(([c, name]) => `<button data-c="${c}" title="${name}" aria-label="${name}" style="background:${c}"></button>`).join("");

// Keys arrive as "Am" or "Bb". A minor key has the same Camelot number as the major key three notes up: A minor is 8A, C major is 8B.
const NOTES = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];
const KEYS = Object.fromEntries(NOTES.flatMap((n, i) => {
  const pretty = n.replace("b", "♭").replace("#", "♯"), num = (note) => (note * 7 + 7) % 12 + 1;
  return [[n, { n: num(i), code: num(i) + "B", name: pretty + " major" }], [n + "m", { n: num((i + 3) % 12), code: num((i + 3) % 12) + "A", name: pretty + " minor" }]];
}));
const byCode = Object.entries(KEYS).sort(([, a], [, b]) => a.n - b.n || a.code.localeCompare(b.code));
$("ekey").innerHTML = '<option value="">None</option>' + byCode.map(([id, k]) => `<option value="${id}">${k.code}, ${k.name}</option>`).join("");
const rank = Object.fromEntries(byCode.map(([id], i) => [id, i]));
const SORT = { bpm: (x) => x.bpm ?? 999, key: (x) => rank[x.key] ?? 999 };

const MIDI = ["Bass", "Piano", "Guitar", "Vocals"]; // the same as STEMS in stem_notes.py

// Python sends the whole state several times a second while it splits. Redrawing only what changed keeps focus and the wave outline steady.
const shown = new WeakMap();
function put(el, html) {
  if (shown.get(el) !== html) { el.innerHTML = html; shown.set(el, html); }
}

window.ui = {
  render(state) {
    S = state;
    const { look, wave, ripple, magnetic, waveColor, listen, keys } = state.settings;
    $("skin").value = BurrowUI.setSkin(look);
    $("listen").checked = listen;
    $("keys").value = keys;
    $("wave").checked = wave;
    $("ripple").checked = ripple;
    $("ripple").disabled = !wave;
    $("magnetic").checked = magnetic;
    document.documentElement.classList.toggle("ink", waveColor === "#000000");
    for (const b of $("colours").children) b.setAttribute("aria-pressed", String(b.dataset.c === waveColor));
    BurrowUI.set({ wave, ripple, magnetic, colour: waveColor });

    $("note").textContent = state.note;

    const up = state.update;
    $("version").textContent = `Version ${up.version}.`;
    $("upmsg").textContent = up.msg;
    $("update").hidden = !up.latest;
    $("upcheck").hidden = !!up.latest;
    $("update").textContent = up.install ? `Update to ${up.latest}` : `Get ${up.latest}`;
    $("update").disabled = $("upcheck").disabled = up.busy;

    const dev = $("device");
    const gpu = state.device.includes("GPU");
    dev.classList.toggle("bu-ok", gpu);
    dev.classList.toggle("bu-warn", !gpu && state.device !== "...");
    dev.textContent = state.device === "..." ? "Checking..." : state.device;
    dev.title = gpu ? "Splitting runs on your graphics chip" : "No GPU found: splitting works, just slower";

    put($("stems"), state.stemNames.map((s) => `<button class="bu-chip p-${s}" data-s="${s}"><i></i>${s}</button>`).join(""));
    for (const b of $("stems").children) {
      b.setAttribute("aria-pressed", String(state.settings.stems.includes(b.dataset.s)));
      b.disabled = state.running;
    }
    put($("midistems"), MIDI.map((s) => `<button class="bu-chip p-${s}" data-m="${s}"><i></i>${s}</button>`).join(""));
    for (const b of $("midistems").children) {
      const saved = state.settings.stems.includes(b.dataset.m);
      b.setAttribute("aria-pressed", String(saved && state.settings.midi.includes(b.dataset.m)));
      b.disabled = state.running || !saved;
      b.title = saved ? "" : `Pick ${b.dataset.m} under Stems first`;
    }
    $("outpath").textContent = state.settings.output;

    const by = SORT[$("sort").value];
    const q = by ? [...state.queue].sort((a, b) => by(a) - by(b)) : state.queue; // only the list; Python splits in the order added
    $("sortby").hidden = q.length < 2;
    const n = (st) => q.filter((x) => x.status === st).length;
    $("qsum").textContent = q.length ? `${q.length} track${q.length > 1 ? "s" : ""} · ${n("done")} done · ${n("waiting") + n("working")} to go${n("failed") ? ` · ${n("failed")} failed` : ""}` : "Nothing yet";
    $("clear").style.display = n("done") + n("failed") ? "" : "none";
    const list = $("list");
    const rows = q.length ? q : [null];
    while (list.children.length > rows.length) list.lastElementChild.remove();
    rows.forEach((x, i) => {
      const el = list.children[i] || list.appendChild(document.createElement("div"));
      el.className = x ? `item bu-row ${x.status}` : "bu-quiet";
      put(el, x ? row(x) : "Add some tracks and they'll line up here.");
    });

    const go = $("go");
    const left = n("waiting");
    go.classList.toggle("bu-btn", !state.running);
    go.classList.toggle("bu-btn2", state.running);
    go.textContent = state.running ? "Stop after this track" : left ? `Split ${left} track${left > 1 ? "s" : ""}` : "Split";
    go.disabled = up.busy || (!state.running && !left);
  },
};

function row(x) {
  const acts = [];
  if (x.status === "done") acts.push(`<button class="bu-btn2 s" data-a="open" data-id="${x.id}">Open</button>`, `<button class="bu-btn2 s" data-a="midi" data-id="${x.id}">MIDI</button>`, `<button class="bu-btn2 s" data-a="redo" data-id="${x.id}">Redo</button>`);
  if (x.status === "failed") acts.push(`<button class="bu-btn2 s" data-a="redo" data-id="${x.id}">Retry</button>`, `<button class="bu-btn2 s" data-a="open_log">Details</button>`);
  if (x.status !== "working") acts.push(`<button class="bu-btn2 s" data-a="remove" data-id="${x.id}" title="Remove" aria-label="Remove">✕</button>`);
  const bar = x.status === "working" ? `<span class="bu-meter"><i style="width:${x.pct}%"></i></span><span class="pct">${x.pct}%</span>` : "";
  return `<span class="nm" title="${esc(x.path)}">${esc(x.name)}</span>
    <span class="st">${bar}<span>${esc(x.label)}${x.status === "done" && x.midi.length ? ` · MIDI from ${x.midi.join(", ")}` : ""}</span></span>${tempo(x)}<span class="acts">${acts.join("")}</span>`;
}

function tempo(x) {
  const style = S.settings.keys, k = KEYS[x.key], cls = `tempo${style === "both" ? "" : " short"}`;
  if (x.reading) return `<button class="${cls}" disabled><span class="all"><small>Listening...</small></span></button>`;
  const open = `<button class="${cls}" data-a="edit" data-id="${x.id}" title="Change BPM and key" aria-label="Change BPM and key of ${esc(x.name)}">`;
  if (!x.bpm && !k) return `${open}<span class="all"><small>Add BPM and key</small></span></button>`;
  const key = !k ? "–" : style === "name" ? k.name.replace(" minor", "m").replace(" major", "") : k.code;
  const under = x.unsure ? "Check key" : k && style === "both" ? k.name : "Key";
  return `${open}<span><b>${x.bpm ?? "–"}</b><small>BPM</small></span><span class="${x.unsure ? "unsure" : ""}"><b>${key}</b><small>${under}</small></span></button>`;
}

// The pop-up that corrects one song
let editing = null, taps = [];
function openEditor(id) {
  editing = S.queue.find((q) => q.id === id);
  taps = [];
  const { name, bpm, key, found } = editing;
  $("esong").textContent = name;
  $("ebpm").value = bpm ?? "";
  $("ekey").value = key ?? "";
  $("efound").textContent = found ? `Splitter found ${found.bpm ? `${found.bpm} BPM` : "no steady beat"} and ${found.key ? `${KEYS[found.key].code}, ${KEYS[found.key].name}` : "no key"}.` : "";
  document.querySelector('[data-e="found"]').hidden = !found;
  $("edit").showModal();
}
const EDIT = {
  half() { if ($("ebpm").value) $("ebpm").value = Math.round($("ebpm").value * 5) / 10; },
  double() { if ($("ebpm").value) $("ebpm").value = Math.round($("ebpm").value * 20) / 10; },
  tap() {
    const now = performance.now();
    if (now - taps.at(-1) > 2000) taps = [];
    taps.push(now);
    if (taps.length > 3) $("ebpm").value = Math.round((60000 * (taps.length - 1)) / (now - taps[0]));
  },
  found() { $("ebpm").value = editing.found.bpm ?? ""; $("ekey").value = editing.found.key ?? ""; },
  cancel() { $("edit").close(); },
  save() {
    if (!$("ebpm").reportValidity()) return;
    pywebview.api.set_info(editing.id, $("ebpm").value ? Number($("ebpm").value) : null, $("ekey").value || null);
    $("edit").close();
  },
};

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled || !window.pywebview) return;
  if (b.id === "look") {
    $("lookpop").showModal();
  } else if (b.id === "update") {
    pywebview.api.install_update();
  } else if (b.id === "upcheck") {
    pywebview.api.check_update();
  } else if (b.dataset.c) {
    pywebview.api.set_look({ waveColor: b.dataset.c });
  } else if (b.dataset.s) {
    const on = new Set(S.settings.stems);
    on.has(b.dataset.s) ? on.delete(b.dataset.s) : on.add(b.dataset.s);
    if (on.size) pywebview.api.set_stems([...on]);
  } else if (b.dataset.e) {
    EDIT[b.dataset.e]();
  } else if (b.dataset.m) {
    const on = S.settings.midi;
    pywebview.api.set_midi(on.includes(b.dataset.m) ? on.filter((s) => s !== b.dataset.m) : [...on, b.dataset.m]);
  } else if (b.dataset.a === "midi") {
    openMidi(Number(b.dataset.id));
  } else if (b.dataset.a === "edit") {
    openEditor(Number(b.dataset.id));
  } else if (b.dataset.a) {
    b.dataset.a === "open_log" ? pywebview.api.open_log() : pywebview.api[b.dataset.a === "open" ? "open_item" : b.dataset.a](Number(b.dataset.id));
  } else if (b.id === "go") {
    S.running ? pywebview.api.stop() : pywebview.api.start();
  }
});

$("skin").addEventListener("change", (e) => pywebview.api.set_look({ look: e.target.value }));
$("keys").addEventListener("change", (e) => pywebview.api.set_look({ keys: e.target.value }));
$("sort").addEventListener("change", () => ui.render(S));
$("ebpm").addEventListener("keydown", (e) => e.key === "Enter" && EDIT.save());
for (const id of ["listen", "wave", "ripple", "magnetic"]) $(id).addEventListener("change", (e) => pywebview.api.set_look({ [id]: e.target.checked }));

// Every card here is as wide as the window, so the buttons inside are what leans toward the pointer ("card: .none").
BurrowUI.start({ pull: ":is(.bu-btn,.bu-btn2,.bu-chip):not(:disabled)", card: ".none" });

// Drag highlight (the drop itself is handled in Python, which gets the real file paths).
let depth = 0;
document.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; $("drop").classList.add("over"); });
document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; $("drop").classList.remove("over"); } });
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); depth = 0; $("drop").classList.remove("over"); });

window.addEventListener("pywebviewready", () => pywebview.api.state().then(ui.render));

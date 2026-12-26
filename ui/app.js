// Burrow Splitter page. Python (burrow_splitter_gui.py) owns the state and calls ui.render(state).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let S = null;

const COLOURS = { "": "The look's own", "#54c7ec": "Blue", "#ffb347": "Amber", "#c78bff": "Violet", "#ff7a90": "Rose", "#ff4fd8": "Pink", "#7dff6a": "Lime" };
$("skin").innerHTML = Object.entries(BurrowUI.SKINS).map(([id, name]) => `<label class="bu-check"><input type="radio" name="skin" value="${id}"><span>${name}</span></label>`).join("");
$("glassBack").innerHTML = Object.entries(BurrowUI.BACKS).map(([id, name]) => `<button data-bu-glass="${id}" title="${name}" aria-label="${name}"></button>`).join("");
$("colours").innerHTML = Object.entries(COLOURS).map(([c, name]) => `<button data-c="${c}" title="${name}" aria-label="${name}"${c && ` style="background:${c}"`}></button>`).join("");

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

// Python sends the whole state several times a second while it splits. Redrawing only what changed keeps focus and movement steady.
const shown = new WeakMap();
function put(el, html) {
  if (shown.get(el) !== html) { el.innerHTML = html; shown.set(el, html); }
}

window.ui = {
  render(state) {
    S = state;
    const { look, glassBack, glassClear, calm, magnetic, waveColor, listen, keys } = state.settings;
    document.querySelector(`#skin [value="${BurrowUI.setSkin(look)}"]`).checked = true;
    $("glass").hidden = look !== "glass";
    $("glassClear").checked = glassClear;
    BurrowUI.setGlass(glassBack, glassClear);
    for (const b of $("glassBack").children) b.setAttribute("aria-pressed", String(b.dataset.buGlass === glassBack));
    $("listen").checked = listen;
    $("keys").value = keys;
    $("calm").checked = calm;
    $("magnetic").checked = magnetic;
    for (const b of $("colours").children) b.setAttribute("aria-pressed", String(b.dataset.c === BurrowUI.readColour(waveColor)));
    BurrowUI.set({ calm, magnetic, colour: waveColor });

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
    dev.dataset.s = gpu ? "ok" : state.device === "..." ? "off" : "warn";
    dev.textContent = state.device === "..." ? "Checking..." : state.device;
    dev.title = gpu ? "Splitting runs on your graphics chip" : "No GPU found: splitting works, just slower";

    put($("stems"), state.stemNames.map((s) => tick("stem", s)).join(""));
    for (const b of document.querySelectorAll("[data-stem]")) {
      b.checked = state.settings.stems.includes(b.dataset.stem);
      b.disabled = state.running;
    }
    put($("midistems"), MIDI.map((s) => tick("midi", s)).join(""));
    for (const b of document.querySelectorAll("[data-midi]")) {
      const saved = state.settings.stems.includes(b.dataset.midi);
      b.checked = saved && state.settings.midi.includes(b.dataset.midi);
      b.disabled = state.running || !saved;
      b.parentElement.title = saved ? "" : `Pick ${b.dataset.midi} under Stems first`;
    }
    $("outpath").textContent = $("outpath").title = state.settings.output;

    const by = SORT[$("sort").value];
    const q = by ? [...state.queue].sort((a, b) => by(a) - by(b)) : state.queue; // only the list; Python splits in the order added
    $("sortby").hidden = q.length < 2;
    const n = (st) => q.filter((x) => x.status === st).length;
    const togo = n("waiting") + n("working");
    $("say").textContent = !togo ? "Add some tracks to begin." : togo === 1 ? "One track is waiting." : `${togo} tracks are waiting.`;
    $("qsum").textContent = q.length ? [`${q.length} track${q.length > 1 ? "s" : ""}`, n("done") && `${n("done")} done`, togo && `${togo} to go`, n("failed") && `${n("failed")} failed`].filter(Boolean).join(", ") : "Nothing yet";
    $("clear").hidden = !(n("done") + n("failed"));
    $("empty").hidden = q.length > 0;
    drawQueue(q);

    const go = $("go");
    const left = n("waiting");
    go.classList.toggle("bu-btn", !state.running);
    go.classList.toggle("bu-btn2", state.running);
    go.textContent = state.running ? "Stop after this track" : left ? `Split ${left} track${left > 1 ? "s" : ""}` : "Split";
    go.disabled = up.busy || (!state.running && !left);
  },
};

const tick = (kind, stem) => `<label class="bu-check"><input type="checkbox" data-${kind}="${stem}"><i class="sq p-${stem}"></i><span>${stem}</span></label>`;

// The queue. Every song keeps its own row, so one that comes, goes or changes places can be seen doing it.
const rows = new Map(); // song id: its row
function drawQueue(q) {
  const list = $("list"), ids = new Set(q.map((x) => x.id)), gone = [...rows].filter(([id]) => !ids.has(id)), added = [];
  for (const [id, el] of gone) {
    rows.delete(id);
    gone.length < 20 ? BurrowUI.leave(el) : el.remove(); // a whole folder at once is too much to move
  }
  for (const x of q) {
    if (!rows.has(x.id)) {
      const el = document.createElement("div");
      el.className = "bu-row item";
      rows.set(x.id, el);
      added.push(el);
      list.append(el);
    }
    const el = rows.get(x.id), working = x.status === "working";
    put(el, row(x));
    // the progress is set apart from the rest of the row: drawn again with it, the mark and the bar would start over every time
    el.querySelector("small").textContent = working ? `${x.pct}%, ${x.label[0].toLowerCase()}${x.label.slice(1)}` : x.label + (x.status === "done" && x.midi.length ? `, MIDI from ${x.midi.join(", ")}` : "");
    el.querySelector(".bu-meter").hidden = !working;
    el.querySelector(".bu-meter>i").style.width = `${x.pct}%`;
  }
  const order = q.map((x) => rows.get(x.id));
  if (order.some((el, i) => i && order[i - 1].compareDocumentPosition(el) & Node.DOCUMENT_POSITION_PRECEDING)) BurrowUI.glide(list, () => list.append(...order));
  if (added.length < 20) for (const el of added) BurrowUI.enter(el);
}

const MARK = { waiting: "off", working: "run", done: "ok", failed: "bad" };
function row(x) {
  const act = (a, words, kind = 2) => `<button class="bu-btn${kind}" data-a="${a}" data-id="${x.id}">${words}</button>`;
  const acts = { waiting: "", working: "", done: act("open", "Open") + act("midi", "MIDI") + act("redo", "Redo"), failed: act("redo", "Retry") + act("open_log", "Details") }[x.status];
  return `<i class="bu-state" data-s="${MARK[x.status]}"></i><div><b title="${esc(x.path)}">${esc(x.name)}</b><small></small><div class="bu-meter"><i></i></div></div>${tempo(x)}<span class="bu-acts">${acts}${x.status === "working" ? "" : act("remove", "Remove", 3)}</span>`;
}

function tempo(x) {
  const style = S.settings.keys, k = KEYS[x.key], cls = `bu-btn3 tempo${style === "both" ? "" : " short"}`;
  if (x.reading) return `<button class="${cls}" disabled><span class="all"><small>Listening...</small></span></button>`;
  const open = `<button class="${cls}" data-a="edit" data-id="${x.id}" title="Change BPM and key" aria-label="Change BPM and key of ${esc(x.name)}">`;
  if (!x.bpm && !k) return `${open}<span class="all"><small>Add BPM and key</small></span></button>`;
  const key = !k ? "–" : style === "name" ? k.name.replace(" minor", "m").replace(" major", "") : k.code;
  const under = x.unsure ? '<span class="bu-state" data-s="warn">Check key</span>' : `<small>${k && style === "both" ? k.name : "Key"}</small>`;
  return `${open}<span><b>${x.bpm ?? "–"}</b><small>BPM</small></span><span><b>${key}</b>${under}</span></button>`;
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
    document.querySelector("#skin :checked").focus(); // the pop-up starts on the first look, not on the one that is on
  } else if (b.id === "update") {
    pywebview.api.install_update();
  } else if (b.id === "upcheck") {
    pywebview.api.check_update();
  } else if (b.dataset.buGlass) {
    pywebview.api.set_look({ glassBack: b.dataset.buGlass });
  } else if ("c" in b.dataset) {
    pywebview.api.set_look({ waveColor: b.dataset.c });
  } else if (b.dataset.e) {
    EDIT[b.dataset.e]();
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

$("stems").addEventListener("change", (e) => {
  const on = [...document.querySelectorAll("[data-stem]:checked")].map((b) => b.dataset.stem);
  if (on.length) pywebview.api.set_stems(on);
  else e.target.checked = true; // the last stem stays on
});
$("midistems").addEventListener("change", ({ target: { checked, dataset } }) => {
  const others = S.settings.midi.filter((s) => s !== dataset.midi);
  pywebview.api.set_midi(checked ? [...others, dataset.midi] : others);
});
$("skin").addEventListener("change", (e) => pywebview.api.set_look({ look: e.target.value }));
$("keys").addEventListener("change", (e) => pywebview.api.set_look({ keys: e.target.value }));
$("sort").addEventListener("change", () => ui.render(S));
$("ebpm").addEventListener("keydown", (e) => e.key === "Enter" && EDIT.save());
for (const id of ["listen", "calm", "magnetic", "glassClear"]) $(id).addEventListener("change", (e) => pywebview.api.set_look({ [id]: e.target.checked }));

BurrowUI.start();

// The whole window takes a drop (the drop itself is handled in Python, which gets the real file paths).
let depth = 0;
document.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; $("drop").hidden = false; });
document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; $("drop").hidden = true; } });
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); depth = 0; $("drop").hidden = true; });

window.addEventListener("pywebviewready", () => pywebview.api.state().then(ui.render));

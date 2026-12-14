// Burrow Splitter page. Python (burrow_splitter_gui.py) owns the state and calls ui.render(state).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let S = null;

window.ui = {
  render(state) {
    S = state;
    const look = ["glass", "clear"].includes(state.settings.look) ? state.settings.look : "classic";
    if (look === "classic") delete document.body.dataset.look; else document.body.dataset.look = look;
    for (const b of document.querySelectorAll("[data-look]")) b.setAttribute("aria-pressed", String(b.dataset.look === look));
    const dev = $("device");
    const gpu = state.device.includes("GPU");
    dev.innerHTML = `<i class="${state.device === "..." ? "idle" : gpu ? "ok" : "warn"}"></i><span>${state.device === "..." ? "Checking..." : esc(state.device)}</span>`;
    dev.title = gpu ? "Splitting runs on your graphics chip" : "No GPU found: splitting works, just slower";

    $("stems").innerHTML = state.stemNames.map((s) =>
      `<button class="pill p-${s} ${state.settings.stems.includes(s) ? "on" : ""}" data-s="${s}" ${state.running ? "disabled" : ""}><i></i>${s}</button>`).join("");
    $("outpath").textContent = state.settings.output;

    const q = state.queue;
    const n = (st) => q.filter((x) => x.status === st).length;
    $("qsum").textContent = q.length ? `${q.length} track${q.length > 1 ? "s" : ""} · ${n("done")} done · ${n("waiting") + n("working")} to go${n("failed") ? ` · ${n("failed")} failed` : ""}` : "Nothing yet";
    $("clear").style.display = n("done") + n("failed") ? "" : "none";
    $("list").innerHTML = q.length ? q.map(row).join("") : `<div class="empty">Add some tracks and they'll line up here.</div>`;

    const go = $("go");
    const left = n("waiting");
    go.className = "go" + (state.running ? " stop" : "");
    go.textContent = state.running ? "Stop after this track" : left ? `Split ${left} track${left > 1 ? "s" : ""}` : "Split";
    go.disabled = !state.running && !left;
  },
};

function row(x) {
  const acts = [];
  if (x.status === "done") acts.push(`<button class="ghost s" data-a="open" data-id="${x.id}">Open</button>`, `<button class="ghost s" data-a="redo" data-id="${x.id}">Redo</button>`);
  if (x.status === "failed") acts.push(`<button class="ghost s" data-a="redo" data-id="${x.id}">Retry</button>`);
  if (x.status !== "working") acts.push(`<button class="ghost s" data-a="remove" data-id="${x.id}" title="Remove">✕</button>`);
  const bar = x.status === "working" ? `<span class="lb"><i style="width:${x.pct}%"></i></span><span class="pct">${x.pct}%</span>` : "";
  return `<div class="item ${x.status}"><span class="nm" title="${esc(x.path)}">${esc(x.name)}</span>
    <span class="st">${bar}<span>${esc(x.label)}</span></span><span class="acts">${acts.join("")}</span></div>`;
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled || !window.pywebview) return;
  if (b.dataset.look) {
    pywebview.api.set_look(b.dataset.look);
  } else if (b.dataset.s) {
    const on = new Set(S.settings.stems);
    on.has(b.dataset.s) ? on.delete(b.dataset.s) : on.add(b.dataset.s);
    if (on.size) pywebview.api.set_stems([...on]);
  } else if (b.dataset.a) {
    pywebview.api[b.dataset.a === "open" ? "open_item" : b.dataset.a](Number(b.dataset.id));
  } else if (b.id === "go") {
    S.running ? pywebview.api.stop() : pywebview.api.start();
  }
});

// Drag highlight (the drop itself is handled in Python, which gets the real file paths).
let depth = 0;
document.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; $("drop").classList.add("over"); });
document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; $("drop").classList.remove("over"); } });
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); depth = 0; $("drop").classList.remove("over"); });

window.addEventListener("pywebviewready", () => pywebview.api.state().then(ui.render));

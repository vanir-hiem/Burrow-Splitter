// The pop-up that shows a stem's notes. Python finds them and writes the file; this draws and plays them.
const PX = 60; // pixels for a second
const HIGH = 190; // pixels; the box is taller, because the scrollbar sits under the notes
const M = { id: 0, stem: "Bass", notes: null, level: 1, audio: null, timer: 0 };
const songOf = () => S.queue.find((q) => q.id === M.id);

function openMidi(id) {
  M.id = id;
  $("msong").textContent = songOf().name;
  $("midi").showModal();
  showStem(songOf().midi[0] || "Bass");
}

// level: leave out to look at what is there, give one to make the file
async function showStem(stem, level) {
  silence();
  Object.assign(M, { stem, notes: null });
  const id = M.id;
  tabs();
  message("Listening for notes...");
  const got = await pywebview.api.midi(id, stem, level ?? null);
  if (!$("midi").open || M.stem !== stem || M.id !== id) return; // moved on meanwhile
  tabs();
  if (!got) return message("This song isn't split anymore.");
  if (got.problem) return message(got.problem);
  if (!got.notes) return message(`No MIDI from ${stem} yet. The stem is already there, so this doesn't split the song again.`, `Make MIDI from ${stem}`);
  Object.assign(M, { notes: got.notes, level: got.level });
  $("mfile").textContent = `${got.notes.length} note${got.notes.length === 1 ? "" : "s"}. Saved as ${got.file}`;
  for (const b of document.querySelectorAll("[data-l]")) b.setAttribute("aria-current", String(Number(b.dataset.l) === got.level));
  $("mtools").classList.remove("off");
  draw();
}

$("mtabs").innerHTML = MIDI.map((s) => `<button class="bu-tab" data-t="${s}"><i class="bu-state"></i> ${s}</button>`).join("");
function tabs() { // the buttons stay, or the one that was pressed would lose the focus
  for (const b of document.querySelectorAll("[data-t]")) {
    const has = !!songOf()?.midi.includes(b.dataset.t);
    b.setAttribute("aria-current", String(b.dataset.t === M.stem));
    b.title = has ? "Has a MIDI file" : "No MIDI file yet";
    b.firstElementChild.dataset.s = has ? "ok" : "off";
  }
}

function message(text, button) {
  $("mtools").classList.add("off");
  $("mfile").textContent = "";
  $("roll").innerHTML = `<div class="none"><span>${esc(text)}</span>${button ? `<button class="bu-btn2" id="mmake">${button}</button>` : ""}</div>`;
}

function draw() {
  if (!M.notes.length) {
    $("roll").innerHTML = '<div class="none">No clear notes in this stem. Try More.</div>';
    return;
  }
  const bpm = songOf()?.bpm, bar = 240 / (bpm || 120), end = Math.max(...M.notes.map(([t, d]) => t + d)) + 1;
  const high = Math.max(...M.notes.map((n) => n[2])) + 2, low = Math.min(...M.notes.map((n) => n[2])) - 1, tall = HIGH / (high - low);
  let lines = "";
  if (bpm) for (let t = bar; t < end; t += bar) lines += `<line x1="${t * PX}" x2="${t * PX}" y1="0" y2="${HIGH}"/>`;
  const boxes = M.notes.map(([t, d, p]) => `<rect x="${(t * PX).toFixed(1)}" y="${((high - p - 1) * tall).toFixed(1)}" width="${Math.max(2, d * PX - 1).toFixed(1)}" height="${Math.max(2, tall - 1).toFixed(1)}"/>`).join("");
  $("roll").className = `p-${M.stem}`;
  $("roll").innerHTML = `<svg width="${Math.ceil(end * PX)}" height="${HIGH}" role="img" aria-label="${M.notes.length} notes from ${M.stem}">${lines}${boxes}<line id="head" y1="0" y2="${HIGH}"/></svg>`;
}

function silence() {
  clearInterval(M.timer);
  M.audio?.close();
  M.audio = null;
  $("mplay").textContent = "Play the notes";
  if ($("head")) $("head").style.visibility = "hidden";
}

// Plays from what is in view. Notes are handed over a second ahead, so a long song doesn't make thousands of sounds at once.
function play() {
  if (M.audio) return silence();
  if (!M.notes?.length) return;
  const audio = (M.audio = new AudioContext()), out = audio.createGain(), roll = $("roll"), from = roll.scrollLeft / PX, zero = audio.currentTime + 0.1;
  const todo = M.notes.filter(([t]) => t >= from), last = Math.max(...M.notes.map(([t, d]) => t + d));
  out.gain.value = 0.12;
  out.connect(audio.destination);
  const step = () => {
    const now = from + audio.currentTime - zero;
    while (todo.length && todo[0][0] < now + 1) {
      const [t, d, p, loud] = todo.shift(), o = audio.createOscillator(), g = audio.createGain(), a = Math.max(audio.currentTime, zero + t - from), z = a + Math.max(0.05, d);
      o.type = "triangle";
      o.frequency.value = 440 * 2 ** ((p - 69) / 12);
      g.gain.setValueAtTime(0, a);
      g.gain.linearRampToValueAtTime(0.3 + (0.7 * loud) / 127, a + 0.01);
      g.gain.setValueAtTime(0.3 + (0.7 * loud) / 127, z - 0.02);
      g.gain.linearRampToValueAtTime(0, z);
      o.connect(g).connect(out);
      o.start(a);
      o.stop(z);
    }
    if (now > last) return silence();
    const x = Math.max(0, now) * PX;
    $("head").setAttribute("x1", x);
    $("head").setAttribute("x2", x);
    $("head").style.visibility = "visible";
    if (x > roll.scrollLeft + roll.clientWidth - 20) roll.scrollLeft = x - 20;
  };
  $("mplay").textContent = "Stop";
  M.timer = setInterval(step, 40);
}

$("midi").addEventListener("close", silence);
$("midi").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.t) showStem(b.dataset.t);
  // these two are out of sight while it listens, and drop the focus
  const back = () => document.activeElement === document.body && (b.isConnected ? b : $("roll")).focus();
  if (b.dataset.l) showStem(M.stem, Number(b.dataset.l)).then(back);
  if (b.id === "mmake") showStem(M.stem, 1).then(back);
  if (b.id === "mplay") play();
  if (b.id === "mopen") pywebview.api.open_item(M.id);
  if (b.id === "mdone") $("midi").close();
});

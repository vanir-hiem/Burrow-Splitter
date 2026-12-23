// Burrow UI skins and movement. Plain script, no dependencies: <script src="burrow-ui.js"></script>, then BurrowUI.start().
// Text is never scaled or tilted, because that blurs it: the pull is a whole-pixel move.
(function (root) {
  const SKINS = { classic: 'Burrow Classic', dark: 'Dark', sunrise: 'Sunrise', lilac: 'Lilac', dusk: 'Dusk', midnight: 'Midnight', glass: 'Glass', paper: 'Paper', notebook: 'Notebook' };
  const PARTS = ['.bu-card', '.bu-btn', '.bu-btn2', '.bu-tab', '.bu-chip'].map((s) => s + ':not(:disabled)').join();
  const STILL = '[data-bu-still],dialog,[popover]'; // the browser draws pop-ups above everything, so the ring would be hidden under them
  const opt = { wave: true, ripple: true, magnetic: true, // wave: the outline; ripple: whether it moves
    colour: '#3ef0ff', calm: false, 
    parts: PARTS, pull: null, card: '.bu-card' }; // an app with its own class names: what the wave goes round, what leans (parts, if not given), and which are cards
  let started = false, sync = () => {};

  function setSkin(id) {
    if (!Object.hasOwn(SKINS, id)) id = 'classic';
    document.documentElement.dataset.buSkin = id;
    return id;
  }
  function set(o) { Object.assign(opt, o); sync(); }

  function start(o) {
    Object.assign(opt, o);
    if (started) return sync();
    started = true;
    const html = document.documentElement, reduce = matchMedia('(prefers-reduced-motion: reduce)');
    const still = () => opt.calm || reduce.matches;

    // ---- magnetic pull: what is within reach leans toward the pointer, the closest most ----
    let px = -1e4, py = -1e4, pullRaf = 0, near = new Set();
    const drop = (e) => { e.classList.remove('bu-near'); e.style.removeProperty('transform'); };
    function pull() {
      pullRaf = 0;
      const next = new Set();
      if (opt.magnetic && !still()) {
        const els = [...document.querySelectorAll(opt.pull || opt.parts)].filter((e) => e.offsetParent && !e.closest(STILL) && !e.parentElement.closest(opt.card));
        const rects = els.map((e) => e.getBoundingClientRect()); // read everything first, then write, so layout runs once
        els.forEach((e, i) => {
          const r = rects[i], big = e.matches(opt.card), reach = big ? 24 : 46, most = big ? 4 : 7;
          const d = Math.hypot(Math.max(r.left - px, 0, px - r.right), Math.max(r.top - py, 0, py - r.bottom));
          if (d > reach || r.width > innerWidth * .9) return;
          const k = most * (1 - d / reach);
          const x = Math.round((px - (r.left + r.width / 2)) / (r.width / 2 + reach) * k), y = Math.round((py - (r.top + r.height / 2)) / (r.height / 2 + reach) * k);
          e.classList.add('bu-pull', 'bu-near'); e.style.transform = x || y ? `translate(${x}px,${y}px)` : ''; next.add(e);
        });
      }
      near.forEach((e) => { if (!next.has(e)) drop(e); });
      near = next;
    }
    const queue = () => { if (!pullRaf) pullRaf = requestAnimationFrame(pull); };
    addEventListener('pointermove', (e) => { if (!opt.magnetic) return; px = e.clientX; py = e.clientY; queue(); }, { passive: true });
    html.addEventListener('pointerleave', () => { px = py = -1e4; queue(); });
    document.addEventListener('dragstart', () => { near.forEach(drop); near.clear(); });

    // ---- the wave: one living outline around what you point at or tab to ----
    const ring = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); ring.id = 'bu-ring'; ring.setAttribute('aria-hidden', 'true');
    ring.innerHTML = '<defs><filter id="bu-glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="5" result="w"/><feGaussianBlur in="SourceGraphic" stdDeviation="1.6" result="n"/><feMerge><feMergeNode in="w"/><feMergeNode in="n"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
      + '<g filter="url(#bu-glow)"><path class="r0"/><path class="r1"/><path class="r2"/><path class="r3"/></g>';
    document.body.append(ring);
    const paths = ring.querySelectorAll('path');
    function perim(w, h, r) {
      const a = Math.PI * r / 2, L = [w - 2 * r, a, h - 2 * r, a, w - 2 * r, a, h - 2 * r, a], P = L.reduce((x, y) => x + y, 0);
      const C = [[w - r, r, -Math.PI / 2], , [w - r, h - r, 0], , [r, h - r, Math.PI / 2], , [r, r, Math.PI]];
      return { P, at(s) {
        s = ((s % P) + P) % P; let i = 0; while (i < 7 && s > L[i]) { s -= L[i]; i++; }
        if (i === 0) return [r + s, 0, 0, -1]; if (i === 2) return [w, r + s, 1, 0]; if (i === 4) return [w - r - s, h, 0, 1]; if (i === 6) return [0, h - r - s, -1, 0];
        const [cx, cy, a0] = C[i - 1], th = a0 + s / r, nx = Math.cos(th), ny = Math.sin(th); return [cx + r * nx, cy + r * ny, nx, ny];
      } };
    }
    function ripple(s, t, head, P) {
      let d = ((s - head) % P + P) % P; d = Math.min(d, P - d);
      return (.22 + .78 * Math.exp(-(d * d) / 7200)) * (.75 + .25 * Math.sin(t * 1.7)) // swells near the head, and the whole ring breathes
        * (3.4 * Math.sin(s / 8.5 - t * 7.5) + 1.3 * Math.sin(s / 3.4 + t * 12) + .9 * Math.sin(s / 21 + t * 2.1));
    }
    let target = null, raf = 0; const t0 = performance.now(), pad = 12;
    function frame(now) {
      raf = 0;
      if (!target || !opt.wave || !target.isConnected || !target.offsetParent) { ring.style.display = 'none'; return; }
      const b = target.getBoundingClientRect(), r = Math.max(1, Math.min(parseFloat(getComputedStyle(target).borderTopLeftRadius) || 8, b.height / 2, b.width / 2));
      Object.assign(ring.style, { display: 'block', left: b.left - pad + 'px', top: b.top - pad + 'px', width: b.width + 2 * pad + 'px', height: b.height + 2 * pad + 'px' });
      const p = perim(b.width, b.height, r), t = (now - t0) / 1000, calm = still() || !opt.ripple, head = (t * Math.max(240, p.P / 1.7)) % p.P;
      const line = (from, len) => {
        let d = '';
        for (let s = from; s <= from + len; s += 2.2) {
          const [x, y, nx, ny] = p.at(s), o = calm ? 0 : ripple(s, t, head, p.P);
          d += (d ? 'L' : 'M') + (x + pad + nx * o).toFixed(1) + ' ' + (y + pad + ny * o).toFixed(1);
        }
        return d;
      };
      const tail = (part) => calm ? '' : line(head - p.P * part, p.P * part);
      [line(0, p.P) + 'Z', tail(.38), calm ? line(0, p.P) + 'Z' : tail(.16), tail(16 / p.P)].forEach((d, i) => paths[i].setAttribute('d', d));
      raf = requestAnimationFrame(frame); // also when calm, so the outline follows scrolling
    }
    const aim = (el) => { target = el && !el.closest(STILL) ? el : null; if (!raf) raf = requestAnimationFrame(frame); };
    document.addEventListener('pointerover', (e) => aim(e.target.closest(opt.parts)));
    html.addEventListener('pointerleave', () => aim(null));
    document.addEventListener('focusin', (e) => aim(e.target.matches(':focus-visible') ? e.target.closest(opt.parts) : null));
    document.addEventListener('focusout', () => { if (target && !target.matches(':hover')) aim(null); });

    sync = () => {
      html.classList.toggle('bu-waves', opt.wave); html.classList.toggle('bu-calm', opt.calm); html.classList.toggle('bu-ink', opt.colour === '#000000');
      html.style.setProperty('--bu-wave', opt.colour);
      queue(); if (!raf) raf = requestAnimationFrame(frame);
    };
    sync();
  }

  root.BurrowUI = Object.assign(root.BurrowUI || {}, { SKINS, setSkin, start, set });
})(globalThis);

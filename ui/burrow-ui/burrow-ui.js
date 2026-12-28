// Burrow UI looks and movement. Plain script, no dependencies: <script src="burrow-ui.js"></script>, then BurrowUI.start().
// Everything that moves shows what just changed. Text is never scaled or tilted, because that blurs it.
(function (root) {
  const SKINS = { burrow: 'Burrow', daylight: 'Daylight', classic: 'Burrow Classic', dark: 'Dark', sunrise: 'Sunrise', lilac: 'Lilac', dusk: 'Dusk', midnight: 'Midnight', glass: 'Glass', paper: 'Paper', notebook: 'Notebook' };
  const BACKS = { aurora: 'Aurora', sunset: 'Sunset', tide: 'Tide', noir: 'Noir', ember: 'Ember', amber: 'Amber', jade: 'Jade', cobalt: 'Cobalt', amethyst: 'Amethyst' }; // the gradients behind Glass
  const NAV = '[data-bu-nav]', HERE = '[aria-selected=true],[aria-current]:not([aria-current=false])';
  const LOOK = ['data-bu-skin', 'data-bu-glass', 'data-bu-clear']; // on <html>: the colours change with these
  const PARTS = ':is(.bu-btn,.bu-btn2,.bu-btn3,.bu-tab):not(:disabled)';
  const STILL = '[data-bu-still],dialog,[popover]'; // nothing in these leans
  const EASE = 'cubic-bezier(.2,.8,.2,1)', SPRING = 'cubic-bezier(.3,1.35,.45,1)'; // --bu-out and --bu-spring in the css
  const opt = { magnetic: false, colour: '', calm: false,
    pull: null, card: null }; // an app with its own class names: what leans toward the pointer, and which of those are cards
  let started = false, sync = () => {};
  const still = () => opt.calm || matchMedia('(prefers-reduced-motion: reduce)').matches;

  function setSkin(id) {
    if (!Object.hasOwn(SKINS, id)) id = 'classic';
    document.documentElement.dataset.buSkin = id;
    return id;
  }
  function setGlass(back, clear) { // what lies behind Glass, and its lighter tint. The other looks don't show it
    if (!Object.hasOwn(BACKS, back)) back = 'aurora';
    document.documentElement.dataset.buGlass = back;
    document.documentElement.toggleAttribute('data-bu-clear', !!clear);
    return back;
  }
  // '#3ef0ff' was every app's default before 1.0, and black cannot be seen on a dark look: both now mean the look's own colour
  function readColour(value) {
    const c = String(value).toLowerCase();
    return /^#[0-9a-f]{6}$/.test(c) && c !== '#3ef0ff' && c !== '#000000' ? c : '';
  }
  function take(o) {
    for (const k in opt) if (k in Object(o)) opt[k] = o[k];
    opt.colour = readColour(opt.colour);
  }
  function set(o) { take(o); sync(); return { ...opt }; }

  // ---- the owner's thread colour, deeper or lighter only as far as it takes to be seen (3:1) on what the thread lies on ----
  const lum = (c) => c.reduce((sum, v, i) => sum + [.2126, .7152, .0722][i] * ((v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4), 0);
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
  const over = ([r, g, b, a = 1], under) => [r, g, b].map((v, i) => v * a + under[i] * (1 - a));
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  function seenOn(colour, grounds) { // mixed with white on dark grounds and black on light ones, which keeps the hue
    const own = rgb(colour), end = lum(grounds[0]) < .18 ? 255 : 0;
    for (let t = 0; t <= 255; t++) {
      const c = own.map((v) => Math.round(v + (end - v) * t / 255));
      if (grounds.every((g) => ratio(c, g) >= 3)) return '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');
    }
    return colour; // nothing is seen on all of them: the owner's own is better than plain black or white
  }
  function fit() {
    const html = document.documentElement, css = html.style;
    const drop = () => ['--bu-here-fit', '--bu-side-here-fit'].forEach((n) => css.removeProperty(n));
    let probe;
    try {
      const page = opt.colour && getComputedStyle(html).getPropertyValue('--bu-page'); // empty without the stylesheet
      if (!page) return drop();
      probe = document.createElement('i'); html.append(probe); // the browser works out var() and light-dark() for us
      probe.style.setProperty('transition', 'none', 'important'); // or an app's transition on everything gives the colour before
      const read = (name) => { probe.style.color = `var(--bu-${name})`; return getComputedStyle(probe).color.match(/[\d.]+/g).map(Number); };
      // a page an app made transparent shows the app's own backdrop, and a gradient may name no #colour: the card stands for both
      const own = page.includes('gradient') ? page.match(/#\w{6}/g)?.map(rgb) : [read('page')].filter((c) => c[3] !== 0);
      const pages = (own?.length ? own : [read('card')]).map((c) => over(c, [255, 255, 255])); // a see-through page at its worst. The tint over Glass only darkens, so it is left out
      const on = (names, under) => names.map((n) => over(read(n), under));
      css.setProperty('--bu-here-fit', seenOn(opt.colour, pages.flatMap((p) => [p, ...on(['card', 'float', 'well', 'sel'], p)])));
      css.setProperty('--bu-side-here-fit', seenOn(opt.colour, pages.flatMap((p) => { const [bar] = on(['side'], p); return [bar, ...on(['side-sel'], bar)]; })));
    } catch { drop(); } // whatever an app's css holds, the look still goes on
    finally { probe?.remove(); }
  }

  const stop = (el, id) => { const going = el.getAnimations().filter((a) => a.id === id); going.forEach((a) => a.cancel()); return going.length; };
  const CONTROLS = 'a[href],button,input,select,textarea,summary,[tabindex]';
  const controls = (el) => [el, ...el.querySelectorAll(CONTROLS)].filter((e) => e.matches(CONTROLS) && e.tabIndex !== -1);
  let moved = false; // the focus, by this script, since a key last went down
  function focus(el) {
    el?.focus({ preventScroll: true });
    const took = !!el && document.activeElement === el; // not when it is off, hidden or on its way out
    if (took) moved = true;
    return took;
  }

  // ---- the thread: one line in every nav, on the item you are at ----
  const at = new WeakMap(); // nav: where its thread is, and on which item
  function thread(nav, jump = false) {
    if (!nav) return;
    const was = at.get(nav) || {}, side = nav.dataset.buNav === 'y', length = side ? 'height' : 'width';
    let line = [...nav.children].find((e) => e.matches('.bu-thread')) || was.line, item = nav.querySelector(HERE);
    if (!line) { line = document.createElement('i'); line.className = 'bu-thread'; line.setAttribute('aria-hidden', 'true'); }
    if (line.parentElement !== nav) nav.append(line); // the same one again after a redraw, so it can go on from where it was
    // an item in a closed fold keeps its full height, so ask the fold: then its head is marked, of the outermost closed one
    for (let e = item; e && e !== nav; e = e.parentElement) { const head = e.matches('.bu-body') && e.previousElementSibling; if (head && head.getAttribute('aria-expanded') !== 'true') item = head; }
    line.hidden = !item?.offsetParent;
    if (line.hidden) return void at.set(nav, { line });
    let x = 0, y = 0;
    for (let e = item; e && e !== nav; e = e.offsetParent) { x += e.offsetLeft; y += e.offsetTop; } // not getBoundingClientRect, which counts the pull and a page scaled to its screen
    if (side) x = 0; else y += item.offsetHeight - 1; // over the rule, also when the tabs wrap
    [x, y] = [x, y].map((n) => Math.round(n * devicePixelRatio) / devicePixelRatio); // on whole dots of the screen, or the line is a blur at 150%
    const size = side ? item.offsetHeight : item.offsetWidth, now = { line, item, text: item.textContent, x, y, size };
    // after a redraw every item is a new one: it is the same place to be if it says the same
    const moved = !jump && was.item && was.item !== item && (was.item.isConnected || was.text !== now.text);
    if (jump) stop(line, 'bu-glide');
    if (moved && !still()) {
      // the spring goes 4% too far and comes back. At the end of a nav that would make a scroll bar flash
      const past = side ? y + size + (y - was.y) * .05 > nav.scrollHeight : x + size + (x - was.x) * .05 > nav.clientWidth + 16;
      const go = (from, to) => line.animate([from, to], { id: 'bu-glide', duration: 420, easing: past ? EASE : SPRING });
      const shown = getComputedStyle(line), long = parseFloat(shown[length]) || was.size; // in the middle of a glide that was still going
      const [dx, dy = 0] = shown.translate.split(' ').map((n) => parseFloat(n) || 0);
      go({ translate: `${was.x + dx - x}px ${was.y + dy - y}px` }, { translate: '0px 0px' });
      if (long !== size || was.size !== size) go({ [length]: long + 'px' }, { [length]: size + 'px' });
    }
    // the place itself is always right at once, and the glide is only what is added to it: so it keeps up with a fold that is still moving
    line.style.transform = `translate(${x}px,${y}px)`;
    line.style[length] = size + 'px';
    at.set(nav, now);
  }

  // ---- folds: the css does the moving ----
  function fold(head, open = head.getAttribute('aria-expanded') !== 'true') {
    const mine = head.parentElement, list = open && head.closest('[data-bu-one]');
    if (list) list.querySelectorAll('.bu-head[aria-expanded=true]').forEach((o) => {
      const f = o.parentElement;
      if (!f.contains(mine) && !mine.contains(f)) o.setAttribute('aria-expanded', 'false'); // not a fold around this one
    });
    head.setAttribute('aria-expanded', open);
  }

  // ---- the pane beside a list: the element right after main, made if there is none ----
  const about = new WeakMap(); // pane: the row it tells about
  function detail(main, node, row) {
    let pane = main?.nextElementSibling;
    if (!pane?.matches('.bu-detail')) {
      if (!main || !node) return;
      pane = document.createElement('aside'); pane.className = 'bu-detail'; pane.setAttribute('aria-label', 'Details');
      main.after(pane);
    }
    const marked = [...main.querySelectorAll('.bu-row[aria-current=true],tr[aria-current=true]')], old = about.get(pane);
    [old, ...marked].forEach((r) => r?.removeAttribute('aria-current'));
    if (node) {
      const has = document.activeElement, inside = pane.contains(has), place = inside ? controls(pane).indexOf(has) : -1, opens = !pane.hasAttribute('data-open');
      if (node.parentElement !== pane) pane.replaceChildren(node);
      about.set(pane, row); row?.setAttribute('aria-current', 'true');
      pane.offsetWidth; // a pane that is new has to be shut for a moment, or it would not glide open
      pane.setAttribute('data-open', '');
      const covers = opens && getComputedStyle(pane).position === 'fixed'; // a narrow window: the row is under the pane now
      if (covers || (inside && !pane.contains(document.activeElement))) {
        const all = controls(pane);
        if (!(covers ? all : [all.find((e) => e.id && e.id === has.id), all[place]]).some(focus)) { pane.tabIndex = -1; focus(pane); }
      }
      return;
    }
    about.delete(pane);
    pane.removeAttribute('data-open');
    const has = document.activeElement; // back to the row, unless the focus is somewhere else on purpose. A list that was redrawn has a new row
    if (!has || has === document.body || pane.contains(has)) focus(old?.isConnected ? old : marked[0]);
  }

  // ---- one message at the bottom of the window ----
  let msg, words, back, undo, timer, early;
  function place() { // a screen reader only speaks what changes in a place it already knows, so the place is there before the message
    if (!msg) {
      const make = (tag, name) => Object.assign(document.createElement(tag), { className: name });
      const said = make('div', ''), button = make('button', 'bu-btn2');
      msg = make('div', 'bu-msg'); words = make('span', '');
      said.setAttribute('role', 'status'); said.style.position = 'absolute'; // takes no room on a page that is a grid or a flex column
      msg.append(words, button); said.append(msg);
      button.onclick = () => { const f = undo; hush(); f?.(); };
      ['pointerenter', 'pointerleave', 'focusin', 'focusout'].forEach((type) => msg.addEventListener(type, (e) => { if (type === 'focusin') back = e.relatedTarget; if (undo) wait(); }));
    }
    if (!msg.isConnected) document.body.append(msg.parentElement);
  }
  function wait() { // an undo stays while someone is on it
    clearTimeout(timer);
    if (msg.hasAttribute('data-open') && !(undo && (msg.matches(':hover') || msg.contains(document.activeElement)))) timer = setTimeout(hush, undo ? 6000 : 2600);
  }
  function hush() {
    clearTimeout(timer); undo = null; msg.removeAttribute('data-open');
    giveBack();
  }
  function giveBack() {
    if (msg.contains(document.activeElement)) { document.activeElement.blur(); focus(back); }
    back = null;
  }
  function message(text, o) {
    if (!document.body) { // too early: the last one is shown when the page is there
      if (!early) document.addEventListener('DOMContentLoaded', () => { if (early) message(...early); }, { once: true });
      early = [text, o];
      return;
    }
    early = null;
    const { undo: call, label = 'Undo' } = o || {};
    place(); msg.offsetWidth; // as with the pane
    const button = msg.children[1]; undo = call;
    msg.setAttribute('data-open', ''); words.textContent = text; // open first: words in a closed box are not spoken
    if (!call) giveBack(); // before the button is gone, or the focus is lost with it
    button.textContent = label; button.hidden = !call;
    wait();
  }

  // ---- lists: a row folds away or unfolds, and what changes places glides there ----
  const FLAT = { height: 0, minHeight: 0, opacity: 0, paddingBlock: 0, marginBlock: 0, borderBlockWidth: 0, overflow: 'clip' };
  const full = (el) => ({ height: getComputedStyle(el).height, overflow: 'clip' });
  function handOver(el) { // the focus of a row that goes: to the next row that has something to press, or else back to one before
    for (const side of ['nextElementSibling', 'previousElementSibling']) for (let e = el[side]; e; e = e[side]) if (controls(e).some(focus)) return;
  }
  async function leave(el) {
    if (el?.contains(document.activeElement)) handOver(el);
    if (el?.isConnected && !still()) {
      const going = el.animate([full(el), FLAT], { id: 'bu-leave', duration: 340, easing: EASE, fill: 'forwards' });
      el.inert = true; // its buttons cannot be pressed a second time
      await new Promise((r) => setTimeout(r, 340)); // not going.finished: that never comes in a window nobody sees
      if (going.playState === 'idle') return; // enter() took it back
      el.inert = false; going.cancel(); // so the same row can be put back later
    }
    el?.remove();
  }
  function enter(el) {
    if (!el?.isConnected) return;
    if (stop(el, 'bu-leave')) el.inert = false;
    if (!still()) el.animate([FLAT, full(el)], { duration: 340, easing: EASE });
  }
  function glide(box, change) {
    if (!box || still()) return void change();
    const was = new Map([...box.children].map((e) => [e, e.getBoundingClientRect()])); // with what is left of a glide that was still going
    change();
    thread(started && box.closest(NAV), true);
    const all = [...box.children]; all.forEach((e) => stop(e, 'bu-glide'));
    const now = all.map((e) => e.getBoundingClientRect()), k = box.offsetWidth / box.getBoundingClientRect().width || 1; // k: a page scaled to its screen. Read everything first, then move
    all.forEach((e, i) => {
      const a = was.get(e), n = now[i]; if (!n.width) return;
      const x = a?.width ? (a.left - n.left) * k : 0, y = a?.width ? (a.top - n.top) * k : 8;
      if (x || y) e.animate([{ translate: `${x}px ${y}px`, ...(a?.width ? {} : { opacity: 0 }) }, {}], { id: 'bu-glide', duration: 420, easing: EASE });
    });
  }

  function start(o) {
    take(o);
    if (started) return sync();
    started = true;
    const html = document.documentElement;

    // ---- one look at the page after anything changed in it. Between changes nothing runs ----
    let raf = 0, sized = new Set();
    const sizes = new ResizeObserver((list) => new Set(list.map((r) => r.target.closest(NAV))).forEach((nav) => thread(nav))); // in this very frame, so the thread stays on an item that a fold is moving
    const changes = new MutationObserver((list) => {
      if (list.some((r) => r.target === html && LOOK.includes(r.attributeName))) fit();
      if (!raf) raf = requestAnimationFrame(look);
    });
    function look() {
      raf = 0;
      if (document.body) place();
      const next = new Set();
      document.querySelectorAll(NAV).forEach((nav) => { thread(nav); next.add(nav); for (const e of nav.children) if (!e.matches('.bu-thread')) next.add(e); });
      sized.forEach((e) => { if (!next.has(e)) sizes.unobserve(e); });
      next.forEach((e) => { if (!sized.has(e)) sizes.observe(e); });
      sized = next;
      changes.takeRecords(); // what was added just now is no reason to look again
    }
    changes.observe(document, { subtree: true, childList: true, attributeFilter: ['aria-current', 'aria-selected', ...LOOK] });
    matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', fit);

    // an Enter that moved the focus is used up: still on its way or held down, it would press what has the focus now
    ['keydown', 'keypress'].forEach((type) => addEventListener(type, (e) => {
      if (type === 'keydown' && !e.repeat) moved = false;
      else if (moved && e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); }
    }, true));
    addEventListener('keydown', (e) => { // on window, so an app that uses Esc for something on top can stop it on the way
      if (e.key !== 'Escape' || e.defaultPrevented || e.isComposing) return;
      const seen = (sel) => [...document.querySelectorAll(sel)].filter((x) => x.getClientRects().length), pane = seen('.bu-detail[data-open]').pop();
      if (!pane || seen('dialog[open],.bu-menu:not([hidden]),[popover]').length) return;
      e.preventDefault(); detail(pane.previousElementSibling, null);
    });

    // ---- magnetic pull: what is within reach leans toward the pointer, the closest most. A whole-pixel move ----
    let px = -1e4, py = -1e4, pullRaf = 0, near = new Set();
    const drop = (e) => { e.classList.remove('bu-near'); e.style.removeProperty('transform'); };
    function pull() {
      pullRaf = 0;
      const next = new Set();
      if (opt.magnetic && !still()) {
        const card = (e) => opt.card && e.closest(opt.card);
        const els = [...document.querySelectorAll(opt.pull || PARTS)].filter((e) => e.offsetParent && !e.closest(STILL) && !card(e.parentElement));
        const rects = els.map((e) => e.getBoundingClientRect()); // read everything first, then write, so layout runs once
        els.forEach((e, i) => {
          const r = rects[i], big = card(e), reach = big ? 24 : 46, most = big ? 4 : 7;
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

    sync = () => {
      html.classList.toggle('bu-calm', !!opt.calm);
      if (opt.colour) html.style.setProperty('--bu-here-set', opt.colour); else html.style.removeProperty('--bu-here-set');
      fit();
      queue();
    };
    sync(); look();
  }

  root.BurrowUI = Object.assign(root.BurrowUI || {}, { SKINS, BACKS, setSkin, setGlass, readColour, start, set, thread, fold, detail, message, leave, enter, glide });
})(globalThis);

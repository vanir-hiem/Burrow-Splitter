"""Burrow Splitter window. Drag tracks in, pick stems, press Split."""
import json
import logging
import logging.handlers
import os
import platform
import subprocess
import sys
import threading
import time
import webbrowser
from importlib import metadata
from pathlib import Path

import webview
from webview.dom import DOMEventHandler, _dnd_state

import burrow_splitter as core
import updates

HERE = Path(__file__).resolve().parent
SETTINGS = Path(os.environ.get("BURROW_SPLITTER_HOME") or HERE) / "settings.json"  # see BURROW_SPLITTER_HOME in burrow_splitter.py
SKINS = ("classic", "dark", "sunrise", "lilac", "dusk", "midnight", "glass", "paper", "notebook")  # the names in ui/burrow-ui/burrow-ui.js
WAVE_COLORS = ("#3ef0ff", "#ff4fd8", "#ffb347", "#7dff6a", "#000000")  # the names are in ui/app.js
LOOK = {"look": SKINS, "wave": (True, False), "ripple": (True, False), "magnetic": (True, False), "waveColor": WAVE_COLORS}  # each look setting and what it may be
VERSION = (HERE / "VERSION").read_text().strip()
UPDATES = SETTINGS.parent / "updates"
LOG = SETTINGS.parent / "splitter.log"
log = logging.getLogger("burrow")
CAN_INSTALL = sys.platform == "win32" and bool(os.environ.get("BURROW_SPLITTER_HOME"))  # the installed Windows app; anywhere else, open the download page
DEFAULTS = {"output": str(Path.home() / "Music" / "Burrow Splitter"), "stems": core.STEMS, **{k: allowed[0] for k, allowed in LOOK.items()}}


def load_settings():
    if not SETTINGS.exists():
        return {**DEFAULTS, "look": "glass"}  # a fresh install; anyone who already has settings keeps their look
    try:
        saved = json.loads(SETTINGS.read_text())
        if saved.get("look") == "clear":  # 0.2.0 had two kinds of glass
            saved["look"] = "glass"
        return {**DEFAULTS, **saved}
    except Exception:
        return dict(DEFAULTS)


def open_path(p):
    p = str(p)
    if sys.platform == "win32":
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])


class Api:
    def __init__(self):
        self._window = None  # private: pywebview walks every public attribute, and walking the window can hang the start
        self.settings = load_settings()
        self.queue = []  # dicts: id, path, name, status, pct, label, out
        self.running = False
        self.stop_flag = False
        self.splitter = None
        self.device = "..."
        self.update = {"version": VERSION, "latest": None, "busy": False, "msg": "", "install": CAN_INSTALL}
        self._release = None
        self._next = 1
        self._lock = threading.Lock()
        self._dialog = threading.Lock()
        self.note = ""  # shown under the drop area
        threading.Thread(target=self._detect_device, daemon=True).start()

    # ---- helpers -------------------------------------------------------
    def _detect_device(self):
        self.device = core.device_name()
        self._push()

    def _save(self):
        SETTINGS.write_text(json.dumps(self.settings, indent=2))

    def _state(self):
        return {
            "queue": self.queue,
            "running": self.running,
            "settings": self.settings,
            "device": self.device,
            "stemNames": core.STEMS,
            "update": self.update,
            "note": self.note,
        }

    def _push(self):
        if self._window:
            try:
                self._window.evaluate_js(f"window.ui && ui.render({json.dumps(self._state())})")
            except Exception:
                pass

    def add_paths(self, paths):
        try:
            found = core.find_tracks(paths)
        except OSError:
            log.exception("Couldn't read %s", paths)
            found = []
        self.note = "" if found else "No audio in there that Splitter can read. Try Add tracks."
        with self._lock:
            known = {q["path"] for q in self.queue}
            for f in found:
                if str(f) in known:
                    continue
                done = core.is_done(self.settings["output"], f.stem, self.settings["stems"])
                self.queue.append({
                    "id": self._next, "path": str(f), "name": f.name,
                    "status": "done" if done else "waiting", "pct": 100 if done else 0,
                    "label": "Already split" if done else "Waiting",
                    "out": str(Path(self.settings["output"]) / f.stem),
                })
                self._next += 1
        self._push()

    # ---- called from the page -----------------------------------------
    def state(self):
        return self._state()

    def _ask(self, *args, **kw):
        """One file window at a time: clicks made while the app is slow would each open their own."""
        if not self._dialog.acquire(blocking=False):
            return None
        try:
            return self._window.create_file_dialog(*args, **kw)
        finally:
            self._dialog.release()

    def pick_files(self):
        exts = ";".join(f"*{e}" for e in sorted(core.AUDIO_EXTS))
        res = self._ask(webview.OPEN_DIALOG, allow_multiple=True, file_types=(f"Audio ({exts})", "All files (*.*)"))
        if res:
            self.add_paths(res)

    def pick_folder(self):
        res = self._ask(webview.FOLDER_DIALOG)
        if res:
            self.add_paths(res)

    def pick_output(self):
        res = self._ask(webview.FOLDER_DIALOG, directory=self.settings["output"])
        if res:
            self.settings["output"] = res[0]
            self._save()
            for q in self.queue:
                if q["status"] != "working":
                    done = core.is_done(res[0], Path(q["path"]).stem, self.settings["stems"])
                    q.update(status="done" if done else "waiting", pct=100 if done else 0,
                             label="Already split" if done else "Waiting",
                             out=str(Path(res[0]) / Path(q["path"]).stem))
            self._push()

    def set_stems(self, stems):
        stems = [s for s in core.STEMS if s in stems]
        if stems:
            self.settings["stems"] = stems
            self._save()
        self._push()

    def set_look(self, change):
        self.settings.update({k: v for k, v in change.items() if v in LOOK.get(k, ())})
        self._save()
        self._push()

    def remove(self, item_id):
        self.queue = [q for q in self.queue if q["id"] != item_id or q["status"] == "working"]
        self._push()

    def clear_done(self):
        self.queue = [q for q in self.queue if q["status"] not in ("done", "failed")]
        self._push()

    def redo(self, item_id):
        for q in self.queue:
            if q["id"] == item_id and q["status"] in ("done", "failed"):
                q.update(status="waiting", pct=0, label="Waiting")
        self._push()

    def open_output(self):
        Path(self.settings["output"]).mkdir(parents=True, exist_ok=True)
        open_path(self.settings["output"])

    def open_item(self, item_id):
        for q in self.queue:
            if q["id"] == item_id and Path(q["out"]).exists():
                open_path(q["out"])

    def open_log(self):
        open_path(LOG)

    def start(self):
        if self.running or self.update["busy"]:
            return
        self.running, self.stop_flag = True, False
        self._push()
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self.stop_flag = True
        self._push()

    # ---- updates --------------------------------------------------------
    def check_update(self):
        if self.update["busy"]:
            return
        self._tell(busy=True, msg="Checking...")
        try:
            self._release = updates.check(VERSION)
            v = self._release and self._release["version"]
            self._tell(busy=False, latest=v, msg=f"Version {v} is out." if v else "You have the newest version.")
        except Exception:  # offline, or GitHub is busy
            self._tell(busy=False, msg="Couldn't reach GitHub. Try again later.")

    def install_update(self):
        if not CAN_INSTALL:
            return webbrowser.open(updates.PAGE)
        if self.update["busy"] or not self._release:
            return
        if self.running:
            return self._tell(msg="Wait for the split to finish, or stop it, then update.")
        self._tell(busy=True, msg="Downloading...")
        try:
            updates.install(self._release, UPDATES, lambda m: m != self.update["msg"] and self._tell(msg=m))
        except Exception as e:
            return self._tell(busy=False, msg=str(e) if type(e) is RuntimeError else "The update stopped. Check your internet connection and try again.")
        self._tell(msg="Installing. Burrow Splitter opens again by itself.")
        self._window.destroy()  # the installer waits until this program has let go of its files

    def _tell(self, **change):
        self.update.update(change)
        self._push()

    # ---- worker --------------------------------------------------------
    def _run(self):
        try:
            if not self.splitter:
                self.splitter = core.Splitter(log=lambda m: None)
            while not self.stop_flag:
                item = next((q for q in self.queue if q["status"] == "waiting"), None)
                if not item:
                    break
                stems, out = list(self.settings["stems"]), self.settings["output"]
                item.update(status="working", pct=0, label="Loading models", out=str(Path(out) / Path(item["path"]).stem))
                self._push()
                t0, last = time.time(), [0.0]

                def progress(frac, label, item=item):
                    item["pct"], item["label"] = round(frac * 100), label
                    if time.time() - last[0] > 0.3 or frac >= 1:
                        last[0] = time.time()
                        self._push()

                try:
                    self.splitter.split(item["path"], out, stems, progress)
                    item.update(status="done", pct=100, label=f"Done in {time.time() - t0:.0f}s")
                except Exception as e:
                    log.exception("Failed: %s", item["path"])
                    item.update(status="failed", label=f"Failed: {e}"[:160])
                if self.splitter.cpu:
                    self.device = "CPU"
                self._push()
        finally:
            self.running = False
            self._push()


def on_drop(api, e):
    files = e.get("dataTransfer", {}).get("files", [])
    paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
    # pywebview pairs each file with its path by name. When the names differ (accents on a Mac, a % sign) the path stays behind here.
    paths += [p for _, p in _dnd_state["paths"]]
    _dnd_state["paths"].clear()
    log.info("Dropped %s, paths %s", [f.get("name") for f in files], paths)
    threading.Thread(target=api.add_paths, args=(paths,), daemon=True).start()


def bind(window, api):
    window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True)
    window.dom.document.events.drop += DOMEventHandler(lambda e: on_drop(api, e), True, True)
    log.info("Ready for drops")
    api._push()
    updates.tidy(UPDATES)
    api.check_update()


def start_log():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(LOG, maxBytes=500_000, backupCount=1, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(h)
    log.setLevel(logging.INFO)
    have = {p: metadata.version(p) for p in ("torch", "audio-separator", "pywebview")}
    log.info("Burrow Splitter %s, %s, %s, %s", VERSION, platform.platform(), platform.machine(), have)


def main():
    start_log()
    api = Api()
    window = webview.create_window(
        "Burrow Splitter", str(HERE / "ui" / "index.html"), js_api=api,
        width=980, height=820, min_size=(760, 560), background_color="#1c1512",
    )
    api._window = window
    webview.start(bind, (window, api))
    if api.splitter:
        api.splitter.close()


if __name__ == "__main__":
    main()

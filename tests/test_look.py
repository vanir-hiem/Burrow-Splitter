"""The look settings. Run from the repo root: python -m unittest discover tests"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for name in ("webview", "webview.dom"):  # the window itself isn't needed here
    sys.modules.setdefault(name, mock.MagicMock())
import burrow_splitter_gui as gui  # noqa: E402


class Look(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.file = self.home / "settings.json"
        for p in (mock.patch.object(gui, "SETTINGS", self.file), mock.patch.object(gui, "LOG", self.home / "splitter.log"),
                  mock.patch.object(gui, "UPDATES", self.home / "updates"), mock.patch.object(gui.core, "MODEL_DIR", self.home / "models"),
                  mock.patch.object(gui.core, "device_name", lambda: "CPU")):
            p.start()
            self.addCleanup(p.stop)

    def test_skins_and_colours_match_the_page(self):
        js = (ROOT / "ui/burrow-ui/burrow-ui.js").read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r"(\w+): '", re.search(r"SKINS = \{(.*?)\}", js)[1])), gui.SKINS)
        self.assertEqual(tuple(re.findall(r"(\w+): '", re.search(r"BACKS = \{(.*?)\}", js)[1])), gui.BACKS)
        app = (ROOT / "ui/app.js").read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r'"(#\w+|)":', re.search(r"COLOURS = \{(.*?)\}", app)[1])), gui.COLOURS)

    def test_a_fresh_install_opens_in_burrow_without_the_pull(self):
        s = gui.load_settings()
        self.assertEqual((s["look"], s["magnetic"], s["calm"], s["waveColor"]), ("burrow", False, False, ""))

    def start(self):
        """Opens the app as main() does, without a window. Gives the look and the pull it opened with."""
        with mock.patch.object(gui, "webview") as webview, mock.patch.object(gui, "start_log", lambda: gui.LOG.touch()):
            gui.main()
        s = webview.create_window.call_args.kwargs["js_api"].settings
        return s["look"], s["magnetic"]

    def test_a_fresh_install_is_still_in_burrow_the_second_time(self):
        self.assertEqual([self.start(), self.start()], [("burrow", False)] * 2)

    def test_an_older_install_that_never_saved_settings_keeps_glass_and_the_pull(self):
        for left in ("splitter.log", "models", "updates"):  # 0.5.1 and later log; the first split leaves models; an update from inside the app leaves its installer
            with self.subTest(left):
                self.file.unlink(missing_ok=True)
                (self.home / "splitter.log").unlink(missing_ok=True)
                sign = self.home / left
                sign.touch() if left.endswith(".log") else sign.mkdir()
                self.assertEqual(self.start(), ("glass", True))
                sign.unlink() if left.endswith(".log") else sign.rmdir()
                self.assertEqual(self.start(), ("glass", True))

    def test_settings_from_the_version_before_come_back_unchanged(self):
        saved = {"output": "X", "stems": ["Vocals"], "midi": ["Bass"], "look": "sunrise", "wave": False, "ripple": True,
                 "magnetic": True, "waveColor": "#ff4fd8", "listen": False, "keys": "name"}
        self.file.write_text(json.dumps(saved))
        self.assertEqual(gui.load_settings(), {**saved, "calm": False, "glassBack": "aurora", "glassClear": False})
        gui.Api().set_look({"keys": "both"})
        self.assertEqual(json.loads(self.file.read_text()), {**saved, "calm": False, "glassBack": "aurora", "glassClear": False, "keys": "both"})

    def test_older_settings_keep_what_they_had(self):
        self.file.write_text(json.dumps({"output": "X"}))
        s = gui.load_settings()
        self.assertEqual((s["look"], s["magnetic"]), ("classic", True))
        self.file.write_text(json.dumps({"look": "clear", "output": "X", "stems": ["Vocals"]}))
        s = gui.load_settings()
        self.assertEqual((s["look"], s["output"], s["stems"]), ("glass", "X", ["Vocals"]))

    def test_choices_are_saved_and_unknown_values_ignored(self):
        gui.Api().set_look({"look": "dusk", "calm": True, "waveColor": "#ff4fd8", "glassBack": "tide", "glassClear": True})
        gui.Api().set_look({"look": "nope", "glassBack": "nope", "waveColor": "red", "output": "Y"})
        s = gui.load_settings()
        self.assertEqual((s["look"], s["calm"], s["waveColor"]), ("dusk", True, "#ff4fd8"))
        self.assertEqual((s["glassBack"], s["glassClear"]), ("tide", True))
        self.assertNotEqual(s["output"], "Y")


class Files(unittest.TestCase):
    """The page uses the shared look as it is meant: no class it doesn't have, no pills."""
    PAGE = sorted(p for p in (ROOT / "ui").iterdir() if p.suffix in (".css", ".html", ".js"))
    PACKAGE = ROOT / "ui/burrow-ui"

    @unittest.skipUnless(shutil.which("node"), "Node isn't installed, so the package's own checker can't run")
    def test_the_package_checker_finds_nothing(self):
        script = """const [check, css, ...files] = process.argv.slice(1), read = (f) => require('fs').readFileSync(f, 'utf8');
            console.log(JSON.stringify(require(check).files(Object.fromEntries(files.map((f) => [require('path').basename(f), read(f)])), read(css))));"""
        out = subprocess.run(["node", "-e", script, self.PACKAGE / "check.js", self.PACKAGE / "burrow-ui.css", *self.PAGE],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out), [])

    def test_every_class_is_in_the_package(self):
        name = r"(?<![\w/-])bu-[a-z0-9-]*[a-z0-9](?![\w-])"
        known = set(re.findall(name, (self.PACKAGE / "burrow-ui.css").read_text(encoding="utf-8")))
        for p in self.PAGE:
            self.assertEqual(set(re.findall(name, p.read_text(encoding="utf-8"))) - known, set(), p.name)

    def test_nothing_is_a_pill(self):
        for r in re.findall(r"border-radius:([^;}]*)", (ROOT / "ui/style.css").read_text(encoding="utf-8")):
            self.assertFalse([n for n in re.findall(r"(\d+)px", r) if int(n) >= 40], r)

    def test_the_fonts_travel_with_the_app(self):
        css = (self.PACKAGE / "burrow-ui.css").read_text(encoding="utf-8")
        fonts = re.findall(r"url\((fonts/[^)]+)\)", css)
        self.assertEqual(len(fonts), 4)
        for f in fonts:
            self.assertTrue((self.PACKAGE / f).is_file(), f)
        self.assertIn('(str(ROOT / "ui"), "app/ui")', (ROOT / "launcher/burrow_splitter.spec").read_text(encoding="utf-8"))


class Update(unittest.TestCase):
    def test_never_in_the_middle_of_a_split_and_a_failure_says_why(self):
        with mock.patch.object(gui.core, "device_name", lambda: "CPU"), mock.patch.object(gui, "CAN_INSTALL", True), \
                mock.patch.object(gui.updates, "check", lambda v: {"version": "9.0.0"}), mock.patch.object(gui.updates, "install") as install:
            api = gui.Api()
            api._window = mock.MagicMock()
            api.check_update()
            api.running = True
            api.install_update()
            install.assert_not_called()
            api.running = False
            install.side_effect = RuntimeError("No match.")
            api.install_update()
            self.assertEqual((api.update["msg"], api.update["busy"]), ("No match.", False))
            api._window.destroy.assert_not_called()
            install.side_effect = None
            api.install_update()
            api._window.destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()

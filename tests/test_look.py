"""The look settings. Run from the repo root: python -m unittest discover tests"""
import json
import re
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
        self.file = Path(tmp.name) / "settings.json"
        for p in (mock.patch.object(gui, "SETTINGS", self.file), mock.patch.object(gui.core, "device_name", lambda: "CPU")):
            p.start()
            self.addCleanup(p.stop)

    def test_skins_and_colours_match_the_page(self):
        js = (ROOT / "ui/burrow-ui/burrow-ui.js").read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r"(\w+): '", re.search(r"SKINS = \{(.*?)\}", js)[1])), gui.SKINS)
        app = (ROOT / "ui/app.js").read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r'"(#\w+)":', re.search(r"COLOURS = \{(.*?)\}", app)[1])), gui.WAVE_COLORS)

    def test_old_settings_still_load(self):
        self.file.write_text(json.dumps({"look": "clear", "output": "X", "stems": ["Vocals"]}))
        s = gui.load_settings()
        self.assertEqual((s["look"], s["output"], s["stems"], s["wave"]), ("glass", "X", ["Vocals"], True))

    def test_choices_are_saved_and_unknown_values_ignored(self):
        gui.Api().set_look({"look": "dusk", "wave": False})
        gui.Api().set_look({"look": "nope", "waveColor": "red", "output": "Y"})
        s = gui.load_settings()
        self.assertEqual((s["look"], s["wave"], s["waveColor"]), ("dusk", False, "#3ef0ff"))
        self.assertNotEqual(s["output"], "Y")


if __name__ == "__main__":
    unittest.main()

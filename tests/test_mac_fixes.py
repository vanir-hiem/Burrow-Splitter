"""What a Mac user reported: graphics errors, stacked file windows, drops that did nothing. Run: python -m unittest discover tests"""
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for name in ("webview", "webview.dom"):
    sys.modules.setdefault(name, mock.MagicMock())
import burrow_splitter as core  # noqa: E402
import burrow_splitter_gui as gui  # noqa: E402

METAL = 'Failed to created pipeline state object, error: Error Domain=AGXMetalG13X Code=2 "Compilation failed"'


class Fallback(unittest.TestCase):
    def splitter(self, *errors):
        sp, self.cpu, errors = core.Splitter(), [], list(errors)
        self.addCleanup(sp.close)

        def once(src, out, stems, progress):
            self.cpu.append(sp.cpu)
            progress(0.5, "Pulling out vocals")
            if errors:
                raise errors.pop(0)
            return "done"
        sp._split = once
        return sp

    def test_a_metal_error_gets_one_fresh_try_then_the_processor_for_good(self):
        sp, labels = self.splitter(RuntimeError(METAL), RuntimeError(METAL)), []
        with self.assertLogs("burrow", "ERROR"):
            self.assertEqual(sp.split("a.wav", "out", progress=lambda f, l: labels.append(l)), "done")
        sp.split("b.wav", "out")
        self.assertEqual(self.cpu, [False, False, True, True])
        self.assertIn("processor", labels[-1])

    def test_other_errors_and_a_failing_processor_are_reported(self):
        for errors in ([RuntimeError("Error opening 'Heavy Metal.wav'")], [RuntimeError(METAL)] * 3):
            sp = self.splitter(*errors)
            with mock.patch.object(core.logging, "getLogger"), self.assertRaises(RuntimeError):
                sp.split("a.wav", "out")
            self.assertEqual(len(self.cpu), len(errors))


class Window(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for p in (mock.patch.object(gui, "SETTINGS", Path(self.tmp.name) / "s.json"), mock.patch.object(gui.core, "device_name", lambda: "CPU")):
            p.start()
            self.addCleanup(p.stop)
        self.api = gui.Api()
        self.api.settings["listen"] = False

    def test_five_quick_clicks_open_one_file_window(self):
        closed, opened = threading.Event(), []
        self.api._window = mock.MagicMock()
        self.api._window.create_file_dialog = lambda *a, **k: (opened.append(1), closed.wait(5))[0]
        clicks = [threading.Thread(target=self.api.pick_files) for _ in range(5)]
        [c.start() for c in clicks]
        [c.join(1) for c in clicks[1:]]
        self.assertEqual(len(opened), 1)
        closed.set()
        [c.join() for c in clicks]
        self.api.pick_files()
        self.assertEqual(len(opened), 2)

    def drop(self, files, left):
        with mock.patch.object(gui, "_dnd_state", {"paths": left}), mock.patch.object(gui.threading, "Thread") as t:
            t.side_effect = lambda target, args=(), daemon=None: mock.Mock(start=lambda: target(*args))
            gui.on_drop(self.api, {"dataTransfer": {"files": files}})
        return [q["name"] for q in self.api.queue]

    def test_a_drop_whose_name_did_not_pair_up_still_lands(self):
        f = Path(self.tmp.name) / "Beyonce\u0301 100%25.wav"
        f.write_bytes(b"x")
        self.assertEqual(self.drop([{"name": "Beyonc\u00e9 100%25.wav"}], [(f.name, str(f))]), [f.name])
        self.assertEqual(self.api.note, "")

    def test_a_useless_drop_says_so(self):
        self.assertEqual(self.drop([{"name": "x"}], []), [])
        self.assertIn("Add tracks", self.api.note)

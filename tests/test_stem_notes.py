"""MIDI from stems: picking notes, the files, and what the window does with them. Needs numpy for the picking. Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_song_info import Folder, Window as SongWindow, gui, np, wav  # noqa: E402
import stem_notes as sn  # noqa: E402


def read(path):
    """(bpm, [(seconds, length, pitch, loudness)]) with a small reader of its own."""
    data = Path(path).read_bytes()
    assert data[:14] == b"MThd\0\0\0\6\0\0\0\1" + sn.TICKS.to_bytes(2, "big") and int.from_bytes(data[18:22], "big") == len(data) - 22
    at, now, tempo, on, out = 22, 0, None, {}, []

    def number():
        nonlocal at
        n = 0
        while True:
            n, at = n << 7 | data[at] & 127, at + 1
            if data[at - 1] < 128:
                return n
    while at < len(data):
        now += number()
        kind = data[at]
        if kind == 0xFF:
            what, at = data[at + 1], at + 2
            size = number()
            tempo = int.from_bytes(data[at:at + size], "big") if what == 0x51 else tempo
            at += size
        else:
            pitch, loud, at = data[at + 1], data[at + 2], at + 3
            if kind == 0x90:
                assert pitch not in on
                on[pitch] = (now, loud)
            else:
                start, loud = on.pop(pitch)
                out.append((start, now - start, pitch, loud))
    assert what == 0x2F and not on
    second = 1e6 / tempo * sn.TICKS
    return 6e7 / tempo, sorted((a / second, b / second, p, v) for a, b, p, v in out)


NOTES = [[0.0, 0.5, 40, 90], [0.5, 0.25, 40, 70], [0.5, 200.0, 52, 1], [201.0, 0.001, 45, 127]]


class Files(Folder):
    def test_notes_keep_their_place_in_seconds_at_any_bpm(self):
        for bpm in (128, 122.5, 87.3, None):
            sn.write_midi(self.dir / "a.mid", NOTES, bpm, "Títle - Bass", 2)
            got, notes = read(self.dir / "a.mid")
            self.assertAlmostEqual(got, bpm or 120, places=2)
            for a, b in zip(notes, NOTES, strict=True):
                self.assertEqual(a[2:], tuple(b[2:]))
                self.assertAlmostEqual(a[0], b[0], delta=0.002)
                self.assertAlmostEqual(a[1], b[1], delta=0.003)
            self.assertEqual(sn.level_of(self.dir / "a.mid"), 2)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["a.mid"])

    def test_someone_elses_or_a_changed_file_is_not_ours(self):
        p = self.dir / "a.mid"
        self.assertIsNone(sn.level_of(p))
        sn.write_midi(p, NOTES, 120, "x", 0)
        data = p.read_bytes()
        p.write_bytes(data.replace(bytes([0x90, 45, 127]), bytes([0x90, 46, 127])))
        self.assertIsNone(sn.level_of(p))


@unittest.skipUnless(np, "needs numpy")
class Picking(unittest.TestCase):
    def pick(self, stem, *notes, level=1):
        note, start = np.zeros((400, 88)), np.zeros((400, 88))
        for t, n, p, v in notes:
            note[t:t + n, p - 21] = v
            start[t, p - 21] = v
        return [(round(t * 100), round(d * 100), p) for t, d, p, _ in sn.pick(np.arange(400) / 100, note, start, stem, level)]

    def test_a_chord_stays_whole_and_a_repeat_is_two_notes(self):
        self.assertEqual(self.pick("Piano", (10, 50, 60, .9), (10, 50, 64, .9), (70, 30, 60, .9), (100, 30, 60, .9)), [(10, 50, 60), (10, 50, 64), (70, 30, 60), (100, 30, 60)])

    def test_bass_is_one_low_note_at_a_time(self):
        self.assertEqual(self.pick("Bass", (10, 60, 33, .8), (11, 40, 45, .95), (40, 20, 52, .9), (60, 40, 35, .8)), [(10, 50, 33), (60, 40, 35)])

    def test_levels_and_the_range_of_the_stem(self):
        faint = [(10, 40, 60, .9), (80, 40, 62, .75), (150, 40, 64, .6), (200, 40, 30, .9)]
        self.assertEqual([len(self.pick("Guitar", *faint, level=n)) for n in (0, 1, 2)], [1, 2, 3])
        self.assertEqual(self.pick("Guitar"), [])


class Window(SongWindow):
    def setUp(self):
        super().setUp()
        self.find = mock.Mock(side_effect=lambda p, s: [NOTES[:1], NOTES[:2], NOTES])
        p = mock.patch.object(gui.stem_notes, "find", self.find)
        p.start()
        self.addCleanup(p.stop)
        self.mid = gui.core.midi_path(self.dir / "out", "Song", "Bass")

    def test_chosen_stems_get_midi_at_the_songs_bpm(self):
        self.assertEqual(self.api.settings["midi"], [])
        self.api.set_midi(["Bass", "Drums", "Vocals"])
        self.assertEqual(self.api.settings["midi"], ["Bass", "Vocals"])
        self.api.set_stems(["Bass", "Drums"])  # no Vocals stem, so no Vocals MIDI
        q = self.add()
        self.api.start()
        self.assertEqual((q["status"], q["midi"]), ("done", ["Bass"]))
        self.assertEqual((read(self.mid)[0], len(read(self.mid)[1])), (128, 2))
        self.api.set_info(q["id"], 64, "Am")
        self.assertAlmostEqual(read(self.mid)[0], 64, places=3)
        self.assertEqual(self.find.call_count, 1)

    def test_the_pop_up_looks_makes_and_changes_level(self):
        q = self.add()
        self.api.start()
        self.assertEqual(self.api.midi(q["id"], "Bass"), {})
        self.assertFalse(self.mid.exists())
        self.assertEqual(self.api.midi(q["id"], "Bass", 1), {"notes": NOTES[:2], "level": 1, "file": "Song - Bass.mid"})
        self.assertEqual(self.api.midi(q["id"], "Bass", 0)["notes"], NOTES[:1])
        self.api._notes.clear()  # opened again another day
        before = self.mid.stat().st_mtime_ns
        self.assertEqual(self.api.midi(q["id"], "Bass")["level"], 0)
        self.assertEqual(self.mid.stat().st_mtime_ns, before)
        for bad in ((q["id"], "Drums", 1), (99, "Bass", 1), (q["id"], "Bass", 7), (q["id"], "../x", 1)):
            self.assertIsNone(self.api.midi(*bad))
        self.stem.unlink()
        self.assertIn("no Bass stem", self.api.midi(q["id"], "Bass")["problem"])

    def test_a_file_changed_elsewhere_is_never_written_over(self):
        self.api.set_midi(["Bass"])
        q = self.add()
        self.api.start()
        self.mid.write_bytes(b"MThd my own work")
        self.assertIn("another program", self.api.midi(q["id"], "Bass")["problem"])
        self.assertIn("another program", self.api.midi(q["id"], "Bass", 2)["problem"])
        self.api.set_info(q["id"], 90, "C")
        self.api.redo(q["id"])
        self.api.start()
        self.assertIn("another program", self.api.note)
        self.assertEqual((q["status"], self.mid.read_bytes()), ("done", b"MThd my own work"))

    def test_midi_that_fails_does_not_fail_the_split(self):
        self.api.set_midi(["Bass"])
        self.find.side_effect = RuntimeError
        q = self.add()
        with self.assertLogs("burrow", "ERROR"):
            self.api.start()
            self.assertIn("didn't work", self.api.midi(q["id"], "Bass", 1)["problem"])
        self.assertEqual((q["status"], q["midi"]), ("done", []))
        self.assertIn("MIDI from Bass", self.api.note)


del SongWindow  # its own tests run in test_song_info
if __name__ == "__main__":
    unittest.main()

"""BPM and key: the sums, the tags inside WAV files, and what the window does with them. Needs numpy. Run: python -m unittest discover tests"""
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for name in ("webview", "webview.dom"):
    sys.modules.setdefault(name, mock.MagicMock())
import burrow_splitter_gui as gui  # noqa: E402
import song_info as si  # noqa: E402

try:
    import numpy as np
except ImportError:  # only the engine has it
    np = None

SOUND = bytes(range(256)) * 40 + b"\1\2"


def wav(path, tail=b""):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setparams((2, 2, 44100, 0, "NONE", ""))
        w.writeframes(SOUND[:len(SOUND) // 4 * 4])
    if tail:
        data = path.read_bytes() + tail
        path.write_bytes(data[:4] + struct.pack("<I", len(data) - 8) + data[8:])
    return path


def sound(path):
    with wave.open(str(path)) as w:
        return w.readframes(w.getnframes())


@unittest.skipUnless(np, "needs numpy")
class Sums(unittest.TestCase):
    def test_tempo_survives_rounding_a_breakdown_and_missed_beats(self):
        for bpm in (87, 122.5, 128, 174):
            t = np.round(np.arange(180) * 60 / bpm / 0.02) * 0.02
            t = np.delete(t, [*range(60, 92), 100, 131])
            self.assertAlmostEqual(si.bpm_from_beats(t), bpm, delta=0.1)

    def test_stray_beats_in_a_breakdown_do_not_bend_the_tempo(self):
        rng = np.random.default_rng(2)
        for bpm in (87, 122.5, 128, 174, 250):
            t = np.arange(180) * 60 / bpm
            t = np.concatenate([t[:60], np.sort(rng.uniform(t[60], t[92], 40)), t[92:]])
            self.assertAlmostEqual(si.bpm_from_beats(np.round(t / 0.02) * 0.02), bpm, delta=0.1)

    def test_wobbly_beats_still_give_the_exact_tempo(self):
        t = np.arange(210) * 60 / 140 + np.where(np.arange(210) % 5 == 3, -0.045, 0)
        self.assertAlmostEqual(si.bpm_from_beats(t), 140, delta=0.05)

    def test_no_steady_beat_gives_none(self):
        rng = np.random.default_rng(1)
        self.assertIsNone(si.bpm_from_beats(np.cumsum(rng.uniform(0.2, 2, 60))))
        self.assertIsNone(si.bpm_from_beats([0, 0.5, 1]))

    def test_every_key_is_told_from_its_own_notes(self):
        for i, key in enumerate(si.KEYS):
            self.assertEqual(si.key_from_chroma(np.roll(si.MAJOR if i < 12 else si.MINOR, i % 12)), (key, True))

    def test_doubt_and_silence(self):
        halfway = np.array(si.MAJOR) + np.roll(si.MINOR, 9)  # C major and A minor at once
        self.assertFalse(si.key_from_chroma(halfway)[1])
        for flat in (np.zeros(12), np.ones(12), np.full(12, np.nan)):
            self.assertEqual(si.key_from_chroma(flat), (None, False))


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class Tags(Folder):
    def test_round_trip_and_the_sound_stays_the_same(self):
        p = wav(self.dir / "a.wav")
        before = sound(p)
        self.assertEqual(si.read_tags(p), (None, None))
        for bpm, key in ((128, "Am"), (122.5, "F#m"), (87.0, None), (None, "Bb"), (None, None)):
            si.write_tags(p, bpm, key)
            self.assertEqual(si.read_tags(p), (bpm, key))
            self.assertEqual(sound(p), before)
            self.assertEqual(struct.unpack("<I", p.read_bytes()[4:8])[0], p.stat().st_size - 8)

    def test_cue_points_from_a_dj_program_are_kept(self):
        for version in (3, 4):
            cue = b"\0application/octet-stream\0\0Serato Markers2\0" + bytes(200)
            size = si._synchsafe(len(cue)) if version == 4 else struct.pack(">I", len(cue))
            frame = b"GEOB" + size + b"\0\0" + cue
            old = frame + b"TBPM" + struct.pack(">I", 4) + b"\0\0" + b"\x0099\0"
            block = b"ID3" + bytes([version, 0, 0]) + si._synchsafe(len(old)) + old
            for after in (b"", b"LIST" + struct.pack("<I", 4) + b"INFO"):  # last in the file, and with something behind it
                p = wav(self.dir / "c.wav", b"id3 " + struct.pack("<I", len(block)) + block + b"\0" * (len(block) % 2) + after)
                self.assertEqual(si.read_tags(p)[0], 99)
                si.write_tags(p, 140, "Dm")
                si.write_tags(p, 141, "Dm")
                self.assertEqual(si.read_tags(p), (141, "Dm"))
                self.assertIn(frame, p.read_bytes().split(b"id3 ")[-1])
                self.assertIn(after, p.read_bytes())
                self.assertEqual(p.read_bytes().count(b"id3 "), 1)

    def test_files_it_does_not_understand_are_left_alone(self):
        odd = b"ID3\x02\0\0" + bytes(4)
        for data in (b"not a wav", b"RIFF\0\0\0\0WAVEdata\xff\xff\xff\xff12"):
            p = self.dir / "x.wav"
            p.write_bytes(data)
            self.assertRaises(ValueError, si.write_tags, p, 120, "C")
            self.assertEqual((p.read_bytes(), si.read_tags(p)), (data, (None, None)))
        p = wav(self.dir / "old.wav", b"id3 " + struct.pack("<I", len(odd)) + odd)
        before = p.read_bytes()
        self.assertRaises(ValueError, si.write_tags, p, 120, "C")
        self.assertEqual(p.read_bytes(), before)


class Window(Folder):
    def setUp(self):
        super().setUp()
        self.heard = {"bpm": 128.0, "key": "Am", "sure": True}
        thread = mock.Mock(side_effect=lambda target, args=(), daemon=None: mock.Mock(start=lambda: target(*args)))
        listener = mock.Mock(return_value=mock.Mock(listen=lambda p: self.heard))
        for p in (mock.patch.object(gui, "SETTINGS", self.dir / "s.json"), mock.patch.object(gui.core, "device_name", lambda: "CPU"),
                  mock.patch.object(gui.core, "find_ffmpeg"), mock.patch.object(gui.threading, "Thread", thread), mock.patch.object(gui.song_info, "Listener", listener)):
            p.start()
            self.addCleanup(p.stop)
        self.api = gui.Api()
        self.api.settings["output"] = str(self.dir / "out")
        self.song = wav(self.dir / "Song.wav")
        self.stem = gui.core.stem_path(self.dir / "out", "Song", "Bass")
        self.api.splitter = mock.Mock(cpu=False)
        self.api.splitter.split = lambda *a: [wav(gui.core.stem_path(self.dir / "out", "Song", s)) for s in gui.core.STEMS]

    def add(self):
        self.api.add_paths([str(self.song)])
        return self.api.queue[-1]

    def test_added_split_and_saved_in_the_stems_only(self):
        mine = self.song.read_bytes()
        q = self.add()
        self.assertEqual((q["bpm"], q["key"], q["unsure"], q["reading"]), (128, "Am", False, False))
        self.api.start()
        self.assertEqual(si.read_tags(self.stem), (128, "Am"))
        self.assertEqual(self.song.read_bytes(), mine)

    def test_an_unsure_key_is_saved_once_someone_confirms_it(self):
        self.heard["sure"] = False
        q = self.add()
        self.assertTrue(q["unsure"])
        self.api.start()
        self.assertEqual(si.read_tags(self.stem), (128, None))
        self.api.set_info(q["id"], 64, "C")
        self.assertEqual(si.read_tags(self.stem), (64, "C"))
        self.api.queue.clear()
        self.heard = None  # it must come from the stems now
        q = self.add()
        self.assertEqual((q["status"], q["bpm"], q["key"], q["unsure"]), ("done", 64, "C", False))

    def test_stems_from_before_are_not_changed_by_adding_the_song(self):
        self.api.splitter.split()
        before = self.stem.read_bytes()
        self.assertEqual(self.add()["key"], "Am")
        self.assertEqual(self.stem.read_bytes(), before)

    def test_switched_off_it_does_not_listen_until_switched_on(self):
        self.api.set_look({"listen": False})
        q = self.add()
        self.assertEqual((q["bpm"], q["reading"]), (None, False))
        self.api.set_look({"listen": True})
        self.assertEqual(q["bpm"], 128)

    def test_nonsense_and_a_song_it_cannot_hear(self):
        with mock.patch.object(gui.song_info, "Listener", side_effect=OSError), self.assertLogs("burrow", "ERROR"):
            q = self.add()
        self.assertEqual((q["status"], q["bpm"], q["key"], q["reading"]), ("waiting", None, None, False))
        for bpm, key in ((5, "C"), ("90", "C"), (True, "C"), (float("nan"), "C"), (90, "H")):
            self.api.set_info(q["id"], bpm, key)
        self.assertIsNone(q["bpm"])

    def test_a_stem_that_is_open_elsewhere_is_mentioned(self):
        q = self.add()
        with mock.patch.object(gui.song_info, "write_tags", side_effect=PermissionError), self.assertLogs("burrow", "ERROR"):
            self.api.start()
        self.assertEqual(q["status"], "done")
        self.assertIn("Couldn't save", self.api.note)


if __name__ == "__main__":
    unittest.main()

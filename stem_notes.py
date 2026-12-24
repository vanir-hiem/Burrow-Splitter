"""The notes in a stem, and MIDI files made from them. The model is Spotify's Basic Pitch (basic_pitch/, Apache 2.0)."""
import re
import struct
import zlib
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "basic_pitch" / "nmp.onnx"
RATE, HOP, WINDOW = 22050, 256, 43844  # what the model wants: 2 seconds at a time
EDGE = 15  # frames at each end of a window that aren't reliable
LOWEST = 21  # MIDI number of the model's first note
# Fewer, normal, more: how clear a start and a note must be, and the shortest note in frames of 12 ms.
# shortcut: set on made-up songs, check against real stems when people report too many or too few notes
MELODY = [(0.7, 0.45, 8), (0.6, 0.4, 8), (0.45, 0.3, 6)]
CHORDS = [(0.8, 0.5, 8), (0.7, 0.45, 8), (0.55, 0.35, 7)]
TICKS = 480  # per beat
MARK = b"Made by Burrow Splitter, notes "  # in every file it writes, followed by the level and a checksum of all that comes after it
# (lowest note, highest note, one at a time)
STEMS = {"Bass": (26, 67, True), "Piano": (21, 108, False), "Guitar": (38, 88, False), "Vocals": (40, 84, True)}


def _listen(sound):
    """(start of each frame in seconds, how clear each of the 88 notes is, how clearly each starts there)"""
    import numpy as np
    import onnxruntime

    run = onnxruntime.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    step = WINDOW - 2 * EDGE * HOP
    sound = np.concatenate([np.zeros(EDGE * HOP, "float32"), sound.astype("float32")])
    times, notes, starts = [], [], []
    for at in range(0, len(sound), step):
        part = sound[at:at + WINDOW]
        part = np.pad(part, (0, WINDOW - len(part)))[None, :, None]
        note, start = run.run(["StatefulPartitionedCall:1", "StatefulPartitionedCall:2"], {run.get_inputs()[0].name: part})
        frames = np.arange(EDGE, EDGE + round(step / HOP))
        times.append((at + (frames - EDGE) * HOP) / RATE)
        notes.append(note[0, frames])
        starts.append(start[0, frames])
    return np.concatenate(times), np.concatenate(notes), np.concatenate(starts)


def pick(times, note, start, stem, level):
    """[start, length, pitch, loudness 1-127] of each note, in seconds, earliest first."""
    import numpy as np

    low, high, single = STEMS[stem]
    clear, hold, shortest = (MELODY if single else CHORDS)[level]
    note, start = note.copy(), start.copy()
    for a in (note, start):
        a[:, :low - LOWEST] = 0
        a[:, high - LOWEST + 1:] = 0
    before, after = np.roll(start, 1, 0), np.roll(start, -1, 0)
    before[0] = after[-1] = 0
    peaks = np.argwhere((start >= clear) & (start > before) & (start >= after))
    found, busy = [], np.full(88, len(times))
    for t, p in peaks[::-1]:  # from the end, so a note stops where the same one starts again
        end, quiet = t + 1, 0
        while end < busy[p] and quiet < 8:
            quiet = quiet + 1 if note[end, p] < hold else 0
            end += 1
        end -= quiet
        if end - t >= shortest:
            found.append((t, end, p, float(note[t:end, p].mean())))
            busy[p] = t
    if single:
        found = _one_at_a_time(found, lowest=stem == "Bass", shortest=shortest)
    last = len(times) - 1
    return [[round(float(times[t]), 3), round(float(times[min(e, last)] - times[t]), 3), int(p) + LOWEST, max(1, min(127, round(127 * v)))] for t, e, p, v in sorted(found)]


def _one_at_a_time(found, lowest, shortest):
    """Overtones look like extra notes. Of notes that start together keep the lowest (bass) or clearest (a voice), and end each when the next begins."""
    out = []
    for n in sorted(found):
        if out and n[0] - out[-1][0] < 5:
            better = n[2] < out[-1][2] if lowest else n[3] > out[-1][3]
            if better:
                out[-1] = n
        elif out and n[0] < out[-1][1] and lowest and (n[2] - out[-1][2]) in (12, 19, 24):
            continue  # an overtone of the note that is still sounding
        else:
            out.append(n)
    ends = [n[0] for n in out[1:]] + [10**9]
    return [(t, min(e, nxt), p, v) for (t, e, p, v), nxt in zip(out, ends) if min(e, nxt) - t >= shortest]


def find(path, stem):
    """The notes at each of the three levels: fewer, normal, more."""
    import librosa

    sound, _ = librosa.load(path, sr=RATE, mono=True)
    if not len(sound) or abs(sound).max() < 1e-3:
        return [[], [], []]
    heard = _listen(sound)
    return [pick(*heard, stem, level) for level in range(3)]


# ---- MIDI files -------------------------------------------------------------

def _length(n):
    """A number the way MIDI writes it: 7 bits at a time."""
    out = [n & 127]
    while n := n >> 7:
        out.insert(0, n & 127 | 128)
    return bytes(out)


def write_midi(path, notes, bpm, name, level):
    """One track. The notes keep their place in seconds, so the file lines up with the stem; without a BPM it says 120."""
    bpm = bpm or 120
    ticks = lambda seconds: round(seconds * bpm / 60 * TICKS)
    meta = lambda kind, data: b"\0\xff" + bytes([kind]) + _length(len(data)) + data
    events = []
    for start, length, pitch, loud in notes:
        on = ticks(start)
        events += [(on, 1, bytes([0x90, pitch, loud])), (max(on + 1, ticks(start + length)), 0, bytes([0x80, pitch, 0]))]
    body = meta(0x51, round(60_000_000 / bpm).to_bytes(3, "big"))
    now = 0
    for at, _, event in sorted(events):  # an end goes before a start at the same moment
        body += _length(at - now) + event
        now = at
    body += meta(0x2F, b"")
    body = meta(3, name.encode()) + meta(1, MARK + b"%d %08x" % (level, zlib.crc32(body))) + body
    data = b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS) + b"MTrk" + struct.pack(">I", len(body)) + body
    part = Path(path).with_suffix(".part")
    part.write_bytes(data)
    part.replace(path)


def level_of(path):
    """The level a MIDI file was made at, or None when Splitter didn't make it or someone changed it since."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    found = re.search(re.escape(MARK) + rb"([012]) ([0-9a-f]{8})", data)
    return int(found[1]) if found and int(found[2], 16) == zlib.crc32(data[found.end():]) else None

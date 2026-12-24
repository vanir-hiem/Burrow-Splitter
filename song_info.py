"""BPM and key: finding them in a song (Listener), and keeping them inside WAV files (write_tags, read_tags)."""
import re
import struct
from pathlib import Path

NOTES = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
KEYS = NOTES + [n + "m" for n in NOTES]  # written the way the ID3 key tag wants it; "Am" is A minor
BPM_MIN, BPM_MAX = 40, 260
RATE = 22050
LISTEN = 90  # seconds, from the middle of the song; the whole song would take minutes on a slow computer
SURE = 0.08  # how far the best key must be ahead of the next one. shortcut: tuned on made-up songs, check it against real tracks with known keys
BEAT_MODEL = "beat_this-small0.ckpt"
BEAT_URL = "https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/small0.ckpt"
BEAT_SHA256 = "6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b"

# How much each note belongs to a key, counted from its root (Krumhansl and Kessler, 1982)
MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MINOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def bpm_from_beats(times):
    """The steady tempo behind these beat times (seconds), or None if there isn't one."""
    import numpy as np

    if len(times) < 16:
        return None
    times = np.asarray(times, dtype=float)
    gaps = np.diff(times)
    beat = np.median(gaps)
    steady = np.abs(gaps - beat) < 0.15 * beat  # beats wobble by up to 0.05 s around a steady tempo
    if steady.mean() < 0.6:
        return None
    # Break the song wherever a gap is odd (a breakdown, a missed beat), then find the one tempo that fits every steady run.
    run = np.concatenate([[0], np.cumsum(~steady)])
    size = np.bincount(run)
    count = np.arange(len(times), dtype=float)
    count -= (np.bincount(run, count) / size)[run]
    offset = times - (np.bincount(run, times) / size)[run]
    bpm = 60 * (count @ count) / (count @ offset)
    return round(float(bpm), 1) if BPM_MIN <= bpm <= BPM_MAX else None


def key_from_chroma(chroma):
    """(key, sure) for the strength of each of the 12 notes, or (None, False) for silence and flat noise."""
    import numpy as np

    chroma = np.asarray(chroma, dtype=float)
    if not np.isfinite(chroma).all() or chroma.std() < 0.02 * max(chroma.max(), 1e-9):
        return None, False
    fit = [np.corrcoef(np.roll(p, i), chroma)[0, 1] for p in (MAJOR, MINOR) for i in range(12)]
    best, second = np.argsort(fit)[::-1][:2]
    return KEYS[best], bool(fit[best] - fit[second] >= SURE)


class Listener:
    """Finds BPM and key. Works on the processor, so it can run while a split has the graphics chip."""

    def __init__(self, model_dir):
        self.model = Path(model_dir) / BEAT_MODEL
        self.beats = None

    def _load(self):
        import torch
        from beat_this.inference import Audio2Beats

        if not self.model.exists():
            self.model.parent.mkdir(parents=True, exist_ok=True)
            torch.hub.download_url_to_file(BEAT_URL, str(self.model), hash_prefix=BEAT_SHA256, progress=False)  # lands under its own name only when complete
        self.beats = Audio2Beats(str(self.model), device="cpu")

    def listen(self, path):
        """{"bpm": 128.0 or None, "key": "Am" or None, "sure": True or False}"""
        import librosa
        import numpy as np

        if not self.beats:
            self._load()
        start = max(0, (librosa.get_duration(path=path) - LISTEN) / 2)
        sound, _ = librosa.load(path, sr=RATE, mono=True, offset=start, duration=LISTEN)
        if not len(sound) or np.abs(sound).max() < 1e-4:
            return {"bpm": None, "key": None, "sure": False}
        bpm = bpm_from_beats(self.beats(sound, RATE)[0])
        key, sure = key_from_chroma(librosa.feature.chroma_cqt(y=librosa.effects.harmonic(sound), sr=RATE).mean(axis=1))
        return {"bpm": bpm, "key": key, "sure": sure}


# ---- tags in WAV files ------------------------------------------------------
# DJ programs read these from an ID3 block inside the WAV. They also keep their own things there, such as cue points,
# so everything that isn't BPM or key is copied over untouched.

def _chunks(f):
    """(name, start of its header, size) for each block in an open WAV file."""
    f.seek(0, 2)
    end = f.tell()
    f.seek(0)
    head = f.read(12)
    if len(head) < 12 or head[:4] != b"RIFF" or head[8:] != b"WAVE":
        raise ValueError("not a WAV file")
    out, at = [], 12
    while at + 8 <= end:
        f.seek(at)
        name, size = struct.unpack("<4sI", f.read(8))
        if at + 8 + size > end:
            raise ValueError("this WAV file is cut short")
        out.append((name, at, size))
        at += 8 + size + size % 2
    return out


def _synchsafe(n):
    return bytes((n >> s) & 127 for s in (21, 14, 7, 0))


def _frames(block):
    """(version, [(name, the whole frame as bytes)]) from an ID3 block."""
    if len(block) < 10 or block[:3] != b"ID3" or block[3] not in (3, 4) or block[5]:
        raise ValueError("this file's tags are of a kind Splitter can't change")
    def number(b, safe):
        return sum(x << s for x, s in zip(b, (21, 14, 7, 0) if safe else (24, 16, 8, 0)))
    version, end, at, out = block[3], 10 + number(block[6:10], True), 10, []
    while at + 10 <= min(end, len(block)) and block[at]:
        size = number(block[at + 4:at + 8], version == 4)
        if at + 10 + size > len(block):
            raise ValueError("this file's tags are damaged")
        out.append((block[at:at + 4].decode("latin-1"), block[at:at + 10 + size]))
        at += 10 + size
    return version, out


def _read_block(f):
    """(blocks, the ID3 one or None, its bytes)"""
    blocks = _chunks(f)
    tag = next((c for c in blocks if c[0].lower() == b"id3 "), None)
    if not tag:
        return blocks, None, b""
    f.seek(tag[1] + 8)
    return blocks, tag, f.read(tag[2])


def write_tags(path, bpm, key):
    """Puts BPM and key in a WAV file, or takes them out where they are None. The sound isn't touched."""
    with open(path, "r+b") as f:
        _, tag, block = _read_block(f)
        version, frames = _frames(block) if tag else (3, [])
        keep = [raw for name, raw in frames if name not in ("TBPM", "TKEY")]
        for name, value in (("TBPM", bpm and f"{bpm:g}"), ("TKEY", key)):
            if value:
                body = b"\0" + value.encode("latin-1")
                keep.append(name.encode() + struct.pack(">I", len(body)) + b"\0\0" + body)  # under 128 bytes, both ID3 versions write the size the same way
        body = b"".join(keep)
        new = b"ID3" + bytes([version, 0, 0]) + _synchsafe(len(body)) + body
        new += b"\0" * (len(new) % 2)
        f.seek(0, 2)
        end = f.tell()
        if tag and tag[1] + 8 + tag[2] + tag[2] % 2 >= end:
            at = tag[1]
        else:
            at = end + end % 2
            f.write(b"\0" * (end % 2))
        f.seek(at)
        f.write(b"id3 " + struct.pack("<I", len(new)) + new)
        f.truncate()
        f.seek(4)
        f.write(struct.pack("<I", at + 8 + len(new) - 8))
        if tag and tag[1] != at:  # something was stored after the old tags: blank them now the new ones are in
            f.seek(tag[1])
            f.write(b"JUNK")


def read_tags(path):
    """(bpm, key) from a WAV file; None for what isn't there or can't be read."""
    try:
        with open(path, "rb") as f:
            _, tag, block = _read_block(f)
        found = {name: raw[11:].split(b"\0")[0].decode("latin-1").strip() for name, raw in (_frames(block)[1] if tag else []) if raw[10:11] in (b"\0", b"\3")}
    except (OSError, ValueError):
        return None, None
    bpm, key = found.get("TBPM", ""), found.get("TKEY")
    bpm = float(bpm) if re.fullmatch(r"\d{2,3}(\.\d+)?", bpm) else None
    return bpm if bpm and BPM_MIN <= bpm <= BPM_MAX else None, key if key in KEYS else None

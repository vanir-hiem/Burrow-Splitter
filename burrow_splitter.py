"""Burrow Splitter: batch-split tracks into DJ stems (WAV).

Pass 1: BS-RoFormer pulls the vocals out (cleanest vocal model available).
Pass 2: Demucs 6-stem splits the instrumental into drums, bass, guitar, piano, other.

Use the window (burrow_splitter_gui.py, started by the run_ scripts) or the command line:
    python burrow_splitter.py [input folder] [-o output folder] [--redo] [--stems Vocals,Drums]
"""
import argparse
import gc
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aif", ".aiff", ".m4a", ".ogg", ".opus", ".wma", ".alac"}
STEMS = ["Vocals", "Drums", "Bass", "Guitar", "Piano", "Other"]
VOCAL_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
SPLIT_MODEL = "htdemucs_6s.yaml"

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BURROW_SPLITTER_HOME") or HERE)  # packaged installs keep models and settings in the user folder
MODEL_DIR = DATA / "models"


def stem_path(out_dir: Path, track: str, stem: str) -> Path:
    return Path(out_dir) / track / f"{track} - {stem}.wav"


def midi_path(out_dir: Path, track: str, stem: str) -> Path:
    return Path(out_dir) / track / f"{track} - {stem}.mid"


def is_done(out_dir: Path, track: str, stems=STEMS) -> bool:
    return all(stem_path(out_dir, track, s).exists() for s in stems)


def find_tracks(paths):
    """Audio files in the given files and folders (folders are searched recursively)."""
    found = []
    for p in map(Path, paths):
        if p.is_dir():
            found += [f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in AUDIO_EXTS]
        elif p.is_file() and p.suffix.lower() in AUDIO_EXTS:
            found.append(p)
    seen, out = set(), []
    for f in sorted(found):
        if f.resolve() not in seen:
            seen.add(f.resolve())
            out.append(f)
    return out


def device_name() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "NVIDIA GPU"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "Apple GPU"
    except Exception:
        pass
    return "CPU"


_ffmpeg = threading.Lock()


def find_ffmpeg():
    """Puts ffmpeg within reach (the first time, that is a download). Locked, because splitting and listening both ask."""
    with _ffmpeg:
        try:
            import static_ffmpeg
            static_ffmpeg.add_paths(weak=True)
        except ImportError:
            pass


def _hook_progress(callback):
    """Report the models' own tqdm progress bars as fractions (0..1) to callback."""
    import tqdm.std

    if getattr(tqdm.std.tqdm, "_burrow_hooked", False):
        tqdm.std.tqdm._burrow_cb[0] = callback
        return
    cb = [callback]
    orig = tqdm.std.tqdm.update

    def update(self, n=1):
        r = orig(self, n)
        if cb[0] and self.total and self.unit == "it":
            cb[0](min(1.0, self.n / self.total))
        return r

    tqdm.std.tqdm.update = update
    tqdm.std.tqdm._burrow_hooked = True
    tqdm.std.tqdm._burrow_cb = cb


class Splitter:
    """Loads both models once, then splits tracks one at a time."""

    def __init__(self, log=print):
        self.log = log
        self.work_dir = Path(tempfile.mkdtemp(prefix="burrow_"))
        self.sep_vocal = self.sep_split = None
        self.gpu_failures = 0
        self.cpu = False  # True once a Mac's graphics chip has failed twice: the rest of this session runs on the processor

    def _make(self):
        from audio_separator.separator import Separator

        sep = Separator(
            log_level=logging.WARNING,
            model_file_dir=str(MODEL_DIR),
            output_dir=str(self.work_dir),
            output_format="WAV",
            # Keep stem levels true to the original so they sum back to the full mix.
            normalization_threshold=1.0,
            sample_rate=44100,
        )
        if self.cpu:
            sep.torch_device = sep.torch_device_cpu
        return sep

    def load(self):
        if self.sep_vocal:
            return
        find_ffmpeg()
        self.log("Loading models (first run downloads about 700 MB)...")
        self.sep_vocal = self._make()
        self.sep_vocal.load_model(model_filename=VOCAL_MODEL)
        self.sep_split = self._make()
        self.sep_split.load_model(model_filename=SPLIT_MODEL)

    def split(self, src: Path, out_dir: Path, stems=STEMS, progress=None):
        """Split one track. progress(fraction, label) is called along the way."""
        progress = progress or (lambda f, label: None)
        while not self.cpu:
            try:
                return self._split(src, out_dir, stems, progress)
            except RuntimeError as e:
                # PyTorch builds its Metal programs while it runs, and macOS sometimes refuses one ("Failed to created pipeline state object").
                if not re.search(r"pipeline state|MPS backend|Error Domain=", str(e)):
                    raise
                self.gpu_failures += 1
                self.cpu = self.gpu_failures > 1  # one fresh try on the graphics chip, because the processor is many times slower
                logging.getLogger("burrow").exception("The graphics chip failed on %s; trying again on the %s", src, "processor" if self.cpu else "graphics chip")
            self.sep_vocal = self.sep_split = None
            gc.collect()  # let go of the models before loading them again
        return self._split(src, out_dir, stems, lambda f, label: progress(f, label if f >= 1 else label + " (on the processor, much slower)"))

    def _split(self, src, out_dir, stems, progress):
        import numpy as np
        import soundfile as sf

        self.load()
        src, out_dir = Path(src), Path(out_dir)
        track = src.stem
        wd = self.work_dir
        for f in wd.iterdir():
            f.unlink()

        # Pass 1: vocals vs instrumental (0-60% of the bar)
        progress(0.0, "Pulling out vocals")
        _hook_progress(lambda f: progress(0.6 * f, "Pulling out vocals"))
        self.sep_vocal.separate(str(src), custom_output_names={"Vocals": "p1_vocals", "Instrumental": "p1_inst"})

        # Pass 2: split the instrumental into 6 parts (60-97%)
        need_pass2 = any(s != "Vocals" for s in stems)
        if need_pass2:
            progress(0.6, "Splitting instruments")
            _hook_progress(lambda f: progress(0.6 + 0.37 * f, "Splitting instruments"))
            names = {s: f"p2_{s.lower()}" for s in STEMS}
            self.sep_split.separate(str(wd / "p1_inst.wav"), custom_output_names=names)
        _hook_progress(None)

        progress(0.97, "Saving stems")
        (out_dir / track).mkdir(parents=True, exist_ok=True)
        if "Vocals" in stems:
            shutil.move(str(wd / "p1_vocals.wav"), stem_path(out_dir, track, "Vocals"))
        for stem in ["Drums", "Bass", "Guitar", "Piano"]:
            if stem in stems:
                shutil.move(str(wd / f"p2_{stem.lower()}.wav"), stem_path(out_dir, track, stem))
        if "Other" in stems:
            # Whatever vocal leftovers Demucs finds in the instrumental go into Other,
            # so all six stems still add up to the original track.
            other, sr = sf.read(wd / "p2_other.wav", always_2d=True)
            leftover, _ = sf.read(wd / "p2_vocals.wav", always_2d=True)
            n = min(len(other), len(leftover))
            subtype = sf.info(str(wd / "p2_other.wav")).subtype
            sf.write(stem_path(out_dir, track, "Other"), np.clip(other[:n] + leftover[:n], -1, 1), sr, subtype=subtype)
        progress(1.0, "Done")
        return out_dir / track

    def close(self):
        shutil.rmtree(self.work_dir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="Batch-split tracks into DJ stems.")
    ap.add_argument("input", nargs="?", default=str(HERE / "input"), help="folder of tracks (default: ./input)")
    ap.add_argument("-o", "--output", default=str(HERE / "stems"), help="where stems go (default: ./stems)")
    ap.add_argument("--redo", action="store_true", help="re-split tracks that already have stems")
    ap.add_argument("--stems", default=",".join(STEMS), help="which stems to save, e.g. Vocals,Drums")
    args = ap.parse_args()

    stems = [s for s in STEMS if s.lower() in {x.strip().lower() for x in args.stems.split(",")}]
    in_dir, out_dir = Path(args.input), Path(args.output)
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    tracks = find_tracks([in_dir])
    todo = [t for t in tracks if args.redo or not is_done(out_dir, t.stem, stems)]
    print(f"Found {len(tracks)} track(s) in {in_dir}, {len(todo)} to split.")
    if not todo:
        print("Nothing to do. Drop tracks into the input folder and run again.")
        return 0

    sp = Splitter()
    failed = []
    for i, src in enumerate(todo, 1):
        t0 = time.time()
        print(f"[{i}/{len(todo)}] {src.name} ...", flush=True)
        try:
            dest = sp.split(src, out_dir, stems)
            print(f"    done in {time.time() - t0:.0f}s -> {dest}")
        except Exception as e:  # keep going on a bad file
            print(f"    FAILED: {e}")
            failed.append(src.name)
    sp.close()
    print(f"\nFinished. {len(todo) - len(failed)} split, {len(failed)} failed.")
    for name in failed:
        print(f"  failed: {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

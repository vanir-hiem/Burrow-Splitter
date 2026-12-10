"""Burrow Splitter: batch-split tracks into DJ stems (WAV).

Drop tracks into the "input" folder, run this, and get one folder per track in
"stems" with Vocals, Drums, Bass, Guitar, Piano and Other as separate WAVs.

Pass 1: BS-RoFormer pulls the vocals out (cleanest vocal model available).
Pass 2: Demucs 6-stem splits the instrumental into drums, bass, guitar, piano, other.
"""
import argparse
import logging
import shutil
import sys
import tempfile
import time
from pathlib import Path

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aif", ".aiff", ".m4a", ".ogg", ".opus", ".wma", ".alac"}
STEMS = ["Vocals", "Drums", "Bass", "Guitar", "Piano", "Other"]
VOCAL_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
SPLIT_MODEL = "htdemucs_6s.yaml"

HERE = Path(__file__).resolve().parent


def stem_path(out_dir: Path, track: str, stem: str) -> Path:
    return out_dir / track / f"{track} - {stem}.wav"


def is_done(out_dir: Path, track: str) -> bool:
    return all(stem_path(out_dir, track, s).exists() for s in STEMS)


def find_tracks(in_dir: Path):
    return sorted(p for p in in_dir.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTS)


def make_separator(model_dir: Path, work_dir: Path):
    from audio_separator.separator import Separator

    return Separator(
        log_level=logging.WARNING,
        model_file_dir=str(model_dir),
        output_dir=str(work_dir),
        output_format="WAV",
        # Keep stem levels true to the original so they sum back to the full mix.
        normalization_threshold=1.0,
        sample_rate=44100,
    )


def split_track(sep_vocal, sep_split, src: Path, out_dir: Path, work_dir: Path):
    import numpy as np
    import soundfile as sf

    track = src.stem
    for f in work_dir.iterdir():
        f.unlink()

    # Pass 1: vocals vs instrumental
    sep_vocal.separate(str(src), custom_output_names={"Vocals": "p1_vocals", "Instrumental": "p1_inst"})
    vocals = work_dir / "p1_vocals.wav"
    inst = work_dir / "p1_inst.wav"

    # Pass 2: split the instrumental into 6 parts
    names = {"Vocals": "p2_vocals", "Drums": "p2_drums", "Bass": "p2_bass",
             "Guitar": "p2_guitar", "Piano": "p2_piano", "Other": "p2_other"}
    sep_split.separate(str(inst), custom_output_names=names)

    dest = out_dir / track
    dest.mkdir(parents=True, exist_ok=True)
    shutil.move(str(vocals), stem_path(out_dir, track, "Vocals"))
    for stem in ["Drums", "Bass", "Guitar", "Piano"]:
        shutil.move(str(work_dir / f"p2_{stem.lower()}.wav"), stem_path(out_dir, track, stem))

    # Whatever vocal leftovers Demucs finds in the instrumental go into Other,
    # so all six stems still add up to the original track.
    other, sr = sf.read(work_dir / "p2_other.wav", always_2d=True)
    leftover, _ = sf.read(work_dir / "p2_vocals.wav", always_2d=True)
    n = min(len(other), len(leftover))
    mixed = np.clip(other[:n] + leftover[:n], -1.0, 1.0)
    subtype = sf.info(str(stem_path(out_dir, track, "Drums"))).subtype  # match the other stems
    sf.write(stem_path(out_dir, track, "Other"), mixed, sr, subtype=subtype)


def main():
    ap = argparse.ArgumentParser(description="Batch-split tracks into DJ stems.")
    ap.add_argument("input", nargs="?", default=str(HERE / "input"), help="folder of tracks (default: ./input)")
    ap.add_argument("-o", "--output", default=str(HERE / "stems"), help="where stems go (default: ./stems)")
    ap.add_argument("--redo", action="store_true", help="re-split tracks that already have stems")
    args = ap.parse_args()

    try:
        import static_ffmpeg
        static_ffmpeg.add_paths(weak=True)
    except ImportError:
        pass

    in_dir, out_dir = Path(args.input), Path(args.output)
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    tracks = find_tracks(in_dir)
    todo = [t for t in tracks if args.redo or not is_done(out_dir, t.stem)]
    print(f"Found {len(tracks)} track(s) in {in_dir}, {len(todo)} to split.")
    if not todo:
        print("Nothing to do. Drop tracks into the input folder and run again.")
        return 0

    model_dir = HERE / "models"
    work_dir = Path(tempfile.mkdtemp(prefix="burrow_"))
    print("Loading models (first run downloads about 800 MB)...")
    sep_vocal = make_separator(model_dir, work_dir)
    sep_vocal.load_model(model_filename=VOCAL_MODEL)
    sep_split = make_separator(model_dir, work_dir)
    sep_split.load_model(model_filename=SPLIT_MODEL)

    failed = []
    for i, src in enumerate(todo, 1):
        t0 = time.time()
        print(f"[{i}/{len(todo)}] {src.name} ...", flush=True)
        try:
            split_track(sep_vocal, sep_split, src, out_dir, work_dir)
            print(f"    done in {time.time() - t0:.0f}s -> {out_dir / src.stem}")
        except Exception as e:  # keep going on a bad file
            print(f"    FAILED: {e}")
            failed.append(src.name)

    shutil.rmtree(work_dir, ignore_errors=True)
    print(f"\nFinished. {len(todo) - len(failed)} split, {len(failed)} failed.")
    for name in failed:
        print(f"  failed: {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

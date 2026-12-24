# Burrow Splitter

Batch stem splitter for DJ sets (Python 3.12, no build step). Splits tracks into six WAVs: Vocals, Drums, Bass,
Guitar, Piano, Other. Runs on Mac (Apple Silicon) and Windows (NVIDIA or CPU). Public repo: never add personal
details (names, paths with real usernames, hostnames, track libraries).

## Run and check
- Setup: `setup_mac.command` / `setup_windows.bat` (uv makes `.venv` with Python 3.12, `--torch-backend auto` picks CUDA when present).
  By hand: `uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt`.
- Window: `.venv/bin/python burrow_splitter_gui.py`. Command line: `python burrow_splitter.py <input> -o <output> [--stems Vocals,Drums] [--redo]`.
- `python -m unittest discover tests` covers the look settings, updates, the Mac fixes and BPM, key and MIDI (with a stand-in engine) only. Some tests need numpy, so run it with the engine's Python too. Check any other change by splitting a short clip with the command line, then opening the window and splitting from there.
- Headless Linux: the window needs `pywebview[qt]` and runs under `xvfb-run`. The page alone can be previewed by opening `ui/index.html` and calling `ui.render(state)` with a sample state.

## Where things go
- `burrow_splitter.py`: the core. `Splitter` loads both models once and `split(src, out_dir, stems, progress)` does one track.
  Pass 1 is BS-RoFormer (`VOCAL_MODEL`) for vocals vs instrumental; pass 2 is Demucs `htdemucs_6s` on the instrumental.
  Demucs's leftover vocals are added into Other so the six stems sum back to the original. Keep that property.
- `burrow_splitter_gui.py`: pywebview window. `Api` owns the queue and settings (`settings.json`, gitignored) and pushes
  the whole state to the page with `ui.render(state)`. Splitting runs on one background thread. File drops are read in
  Python (`pywebviewFullPath`), not in the page.
- `song_info.py`: BPM (Beat This, `small0` model) and key (note strengths against the Krumhansl profiles), always on the processor so it can run next to a split. Also the ID3 tags inside the stems, written by hand
  because the usual library is GPL. DJ programs keep cue points in the same block, so `write_tags` copies every other frame over. An unsure key is never written until someone confirms it.
- `stem_notes.py`: notes from a stem (Spotify's Basic Pitch model in `basic_pitch/`, run with onnxruntime; the `basic-pitch` package itself doesn't install here) and the MIDI files. The strictness levels differ for one-note stems and chords.
  Each file carries a checksum, so one that was changed in another program is recognised and never written over. `ui/midi.js` draws and plays the notes.
- `updates.py`: looks for and installs new versions (standard library only). Any new `.py` file the window needs also goes in `launcher/burrow_splitter.spec`.
- `ui/`: the page (plain HTML, CSS, JS). Calls Python through `pywebview.api.<method>`. `style.css` is layout only.
- `ui/burrow-ui/`: an unchanged copy (with its fonts) of the shared look, [burrow-ui](https://github.com/vanir-hiem/burrow-ui). Never edit it here; its README says how to update it.
- Keep `Api` attributes that aren't for the page private (`_window`): pywebview walks every public one, and walking the window hangs the start on Windows.
- When a Mac's graphics chip fails (`Splitter.split`), the track gets one fresh try, then the session moves to the processor.
- `splitter.log` (next to `settings.json`) holds versions, drops and full errors. Ask for it with every bug report; it has file names in it, so never paste one in public.
- Progress comes from hooking tqdm's `update` (`_hook_progress`): pass 1 is 0 to 60%, pass 2 60 to 97%, saving the rest.

## Rules
- The look comes from burrow-ui: use its parts (`bu-sec`, `bu-rows`, `bu-check`, `bu-state`, ...) and `--bu-*` values, and no fixed colours apart from the
  six stems. Four shapes, four jobs: a button does something, plain words go somewhere, a tick box or switch chooses, a mark with words tells. Nothing
  is boxed and nothing is a pill: `tests/test_look.py` runs the package's own checker (needs Node). Check a change to the page in Burrow, Daylight and Glass. The look settings and what they may be are in `LOOK` (`burrow_splitter_gui.py`).
- Output naming is `<out>/<Track>/<Track> - <Stem>.wav`. Tracks with every chosen stem present are skipped; don't change the names without a migration.
- Stems keep the original level (`normalization_threshold=1.0`). Don't normalize per stem.
- Model weights download to `models/` at first run and are never committed.
- A release adds a `## New in <x.y.z>: <title>` section to CHANGELOG.md.

## Installers (launcher/, installer/, tools/make_icon.py, .github/workflows/release.yml)
- The packaged app is a small PyInstaller launcher (`launcher/burrow_launcher.py`, `bootstrap.py`, standard library only). First run installs Python 3.12 and `requirements.txt` into the user's data folder with uv, then starts `burrow_splitter_gui.py`. `BURROW_SPLITTER_HOME` points settings.json and models/ there; unset means next to the code, as for the scripts.
- A change to `requirements.txt` re-installs the engine on the next launch (the stamp is its hash). Bump `VERSION` and add a `## New in <x.y.z>:` section to CHANGELOG.md for a release; Actions > Release builds Windows (NSIS) and Mac (dmg), unsigned.
- Check a change to the launcher headless: `BURROW_SPLITTER_HOME=<tmp> BURROW_SPLITTER_APP=<folder with a tiny requirements.txt and a stub burrow_splitter_gui.py> python launcher/burrow_launcher.py --no-gui`.


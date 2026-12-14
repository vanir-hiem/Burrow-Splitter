# Burrow Splitter

Batch stem splitter for DJ sets (Python 3.12, no build step). Splits tracks into six WAVs: Vocals, Drums, Bass,
Guitar, Piano, Other. Runs on Mac (Apple Silicon) and Windows (NVIDIA or CPU). Public repo: never add personal
details (names, paths with real usernames, hostnames, track libraries).

## Run and check
- Setup: `setup_mac.command` / `setup_windows.bat` (uv makes `.venv` with Python 3.12, `--torch-backend auto` picks CUDA when present).
  By hand: `uv venv --python 3.12 .venv && uv pip install --python .venv -r requirements.txt`.
- Window: `.venv/bin/python burrow_splitter_gui.py`. Command line: `python burrow_splitter.py <input> -o <output> [--stems Vocals,Drums] [--redo]`.
- No unit tests yet. Check a change by splitting a short clip with the command line, then opening the window and splitting from there.
- Headless Linux: the window needs `pywebview[qt]` and runs under `xvfb-run`. The page alone can be previewed by opening `ui/index.html` and calling `ui.render(state)` with a sample state.

## Where things go
- `burrow_splitter.py`: the core. `Splitter` loads both models once and `split(src, out_dir, stems, progress)` does one track.
  Pass 1 is BS-RoFormer (`VOCAL_MODEL`) for vocals vs instrumental; pass 2 is Demucs `htdemucs_6s` on the instrumental.
  Demucs's leftover vocals are added into Other so the six stems sum back to the original. Keep that property.
- `burrow_splitter_gui.py`: pywebview window. `Api` owns the queue and settings (`settings.json`, gitignored) and pushes
  the whole state to the page with `ui.render(state)`. Splitting runs on one background thread. File drops are read in
  Python (`pywebviewFullPath`), not in the page.
- `ui/`: the page (plain HTML, CSS, JS). Calls Python through `pywebview.api.<method>`.
- Progress comes from hooking tqdm's `update` (`_hook_progress`): pass 1 is 0 to 60%, pass 2 60 to 97%, saving the rest.

## Rules
- Look matches burrow-hub and burrow-buddy: palette in `ui/style.css` `:root` (bg `#1c1512`, card `#2c221d`, accent `#e0a35a`),
  headings in the `osrs` class (Consolas, yellow `#ff0` / orange `#ff981f`, 1px black shadow), body in Segoe UI. Keep new UI in that style.
- Output naming is `<out>/<Track>/<Track> - <Stem>.wav`. Tracks with every chosen stem present are skipped; don't change the names without a migration.
- Stems keep the original level (`normalization_threshold=1.0`). Don't normalize per stem.
- Model weights download to `models/` at first run and are never committed.
- A release adds a `## New in <x.y.z>: <title>` section to CHANGELOG.md.

## Installers (launcher/, installer/, tools/make_icon.py, .github/workflows/release.yml)
- The packaged app is a small PyInstaller launcher (`launcher/burrow_launcher.py`, `bootstrap.py`, standard library only). First run installs Python 3.12 and `requirements.txt` into the user's data folder with uv, then starts `burrow_splitter_gui.py`. `BURROW_SPLITTER_HOME` points settings.json and models/ there; unset means next to the code, as for the scripts.
- A change to `requirements.txt` re-installs the engine on the next launch (the stamp is its hash). Bump `VERSION` and add a `## New in <x.y.z>:` section to CHANGELOG.md for a release; Actions > Release builds Windows (NSIS) and Mac (dmg), unsigned.
- Check a change to the launcher headless: `BURROW_SPLITTER_HOME=<tmp> BURROW_SPLITTER_APP=<folder with a tiny requirements.txt and a stub burrow_splitter_gui.py> python launcher/burrow_launcher.py --no-gui`.


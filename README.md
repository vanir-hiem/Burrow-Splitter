# Burrow Splitter

Batch-split your tracks into DJ stems: **Vocals, Drums, Bass, Guitar, Piano, Other**, as separate WAV files.
Works on Mac (Apple Silicon) and Windows. Free, runs locally, no uploads.

## How it works

1. **BS-RoFormer** pulls the vocals out (one of the cleanest vocal models available).
2. **Demucs 6-stem** splits what's left into drums, bass, guitar, piano and other.

The six stems add back up to the original track, so nothing gets lost.
Guitar and piano are the hardest stems for any splitter, so expect some bleed between those two and Other.

## Setup (once per computer)

1. Download the latest release ([Releases](https://github.com/vanir-hiem/Burrow-Splitter/releases/latest) > **Source code (zip)**), unzip it, or `git clone` this repo.
2. Run the setup script:
   - **Mac:** double-click `setup_mac.command`. If macOS blocks it, right-click > **Open** > **Open**.
   - **Windows:** double-click `setup_windows.bat`.

Setup installs everything it needs (Python included) into the folder. It uses your NVIDIA card on Windows if you have one, and the Apple Silicon GPU on Mac.

## Splitting tracks

![Burrow Splitter window](docs/screenshots/window.png)

1. Double-click `run_mac.command` or `run_windows.bat` to open the window.
2. Drag tracks or whole folders onto it (or use **Add tracks** / **Add a folder**).
3. Pick which stems you want, and where they go (default: `Music/Burrow Splitter`).
4. Press **Split**. Each track gets its own folder: `<Track name>/<Track name> - Vocals.wav` and so on.

Tracks that already have stems show as "Already split" and are skipped. Use **Redo** to split one again.
The first split downloads the models (about 700 MB) into `models`.

Command line, if you prefer: `python burrow_splitter.py <input folder> -o <output folder> [--stems Vocals,Drums] [--redo]`

## Using the stems

- **Ableton:** drag the six WAVs from a track folder into the arrangement at the same start point. They line up sample-for-sample. Turn warping off, or warp them all together.
- **Rekordbox:** import the stems folder like any other music, then play stems from the same track on different decks, or load them into the Sampler. Rekordbox's own track-stem feature (vocal / inst / drums) works on the original track and is separate from these files.

## Speed (rough guide)

| Machine | Per 4-minute track |
| --- | --- |
| NVIDIA GPU | under a minute |
| Apple Silicon Mac | 1 to 3 minutes |
| CPU only | 10+ minutes |

## License

MIT for this code. The models are downloaded on first run and keep their own licenses: [Demucs](https://github.com/facebookresearch/demucs) (MIT) and the BS-RoFormer vocal model via [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator).

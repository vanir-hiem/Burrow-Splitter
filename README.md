# Burrow Splitter

Batch-split your tracks into DJ stems: **Vocals, Drums, Bass, Guitar, Piano, Other**, as separate WAV files.
Works on Mac (Apple Silicon) and Windows. Free, runs locally, no uploads.

## How it works

1. **BS-RoFormer** pulls the vocals out (one of the cleanest vocal models available).
2. **Demucs 6-stem** splits what's left into drums, bass, guitar, piano and other.

The six stems add back up to the original track, so nothing gets lost.
Guitar and piano are the hardest stems for any splitter, so expect some bleed between those two and Other.

## Install (no terminal needed)

Download the installer from the [latest release](https://github.com/vanir-hiem/Burrow-Splitter/releases/latest):

- **Windows:** `Burrow-Splitter-Setup-<version>.exe`. Run it. If Windows says "Windows protected your PC", click **More info**, then **Run anyway** (the installer isn't code-signed).
- **Mac (Apple Silicon):** `Burrow-Splitter-<version>-mac.dmg`. Drag the app to Applications, then right-click it and choose **Open** the first time.

The first time you open it, it downloads what it needs (about 3 GB, 5 to 15 minutes) and shows its progress; after that it opens straight away.
It uses your NVIDIA card on Windows if you have one, and the Apple Silicon GPU on Mac.

### Updates

The app asks GitHub for a newer version when it opens. On Windows, press **Update** at the bottom of the window and it installs and opens again.
On a Mac, the button opens the download page. Nothing installs unless you press it.

## Run from the folder (for tinkerers)

1. Download the source (`git clone`, or **Source code (zip)** on the release page).
2. Run the setup script once: **Mac:** `setup_mac.command` (right-click > **Open** the first time). **Windows:** `setup_windows.bat`.
3. Open the window with `run_mac.command` or `run_windows.bat`.

## Splitting tracks

![Burrow Splitter window](docs/screenshots/window.png)

1. Open Burrow Splitter (from the installer, or `run_mac.command` / `run_windows.bat`).
2. Drag tracks or whole folders anywhere into the window (or use **Add tracks** / **Add a folder**).
3. Pick which stems you want, and where they go (default: `Music/Burrow Splitter`).
4. Check the BPM and key it found, and click them if they need correcting.
5. Press **Split**. Each track gets its own folder: `<Track name>/<Track name> - Vocals.wav` and so on.

**Settings** at the top right changes the look, the movement, and how BPM and key are found and shown. On a Mac the looks need macOS 14.5 or newer.

Tracks that already have stems show as "Already split" and are skipped. Use **Redo** to split one again.
The first split downloads the models (about 700 MB) into `models`.

Command line, if you prefer: `python burrow_splitter.py <input folder> -o <output folder> [--stems Vocals,Drums] [--redo]`

## BPM and key

Each song you add gets a BPM and a key, found on your own computer from 90 seconds in the middle of the song. **Check key** means it isn't sure: listen before you trust it.
They are saved as tags inside the stem files (your own songs are never changed). A key marked "Check key" is saved once you confirm it. Not every DJ program reads tags from WAV files.
The command line doesn't find BPM and key.

## MIDI

Under **Stems**, choose which stems should also become MIDI: Bass, Piano, Guitar or Vocals. Each gets its own file next to the stem, `<Track name> - Bass.mid`, with the song's BPM inside. The notes keep the timing they were played with.
On a finished song, **MIDI** shows the notes, plays them, and lets you keep fewer or more of them. It also makes MIDI from stems you already have, without splitting again.
Expect some wrong notes, most of all from Guitar and Piano, where stems bleed into each other. Drums aren't supported.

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

`basic_pitch/` holds the note-finding model from [Basic Pitch](https://github.com/spotify/basic-pitch) by Spotify (Apache 2.0, license and notice are in the folder).
MIT for this code. The models are downloaded on first run and keep their own licenses: [Demucs](https://github.com/facebookresearch/demucs) (MIT), [Beat This](https://github.com/CPJKU/beat_this) for the BPM (MIT) and the BS-RoFormer vocal model via [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator).

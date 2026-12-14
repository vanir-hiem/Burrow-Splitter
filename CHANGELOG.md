# Changelog

## New in 0.2.0: Glass look and a real installer
- **An installer for people who don't want a terminal.** Windows: `Burrow-Splitter-Setup-<version>.exe` (no admin rights, Start menu and desktop shortcut). Mac (Apple Silicon): `Burrow-Splitter-<version>-mac.dmg`. Both are small; the first time you open the app it downloads what it needs (about 3 GB, 5 to 15 minutes) with a progress window, then it opens straight away. The engine, models and settings live in your user folder (`%LOCALAPPDATA%\Burrow Splitter` on Windows, `~/Library/Application Support/Burrow Splitter` on Mac). The scripts and running from the folder still work as before.
- Neither installer is code-signed: Windows may show "Windows protected your PC" (More info, Run anyway) and on Mac you right-click the app and choose Open the first time.
- **Classic / Glass / Clear** at the top of the window. Glass is a Liquid Glass look: frosted cards over a soft light of the Burrow and stem colours, pill buttons, and chosen stems that glow in their own colour. Clear is the more see-through version. Saved in settings.json as `look`; Classic stays the default.

## New in 0.1.0: First release

- Splits tracks into six WAV stems: Vocals, Drums, Bass, Guitar, Piano, Other.
- Two passes: BS-RoFormer for clean vocals, then Demucs 6-stem for the instruments. Stems add back up to the original.
- Burrow-style window: drag in tracks or folders, pick stems, watch progress per track, skip tracks already split.
- One-click setup and run scripts for Mac (Apple Silicon GPU) and Windows (NVIDIA GPU if present).
- Command line for batch jobs: `python burrow_splitter.py <folder> -o <output>`.

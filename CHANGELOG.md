# Changelog

## Unreleased: Glass look
- **Classic / Glass / Clear** at the top of the window. Glass is a Liquid Glass look: frosted cards over a soft light of the Burrow and stem colours, pill buttons, and chosen stems that glow in their own colour. Clear is the more see-through version. Saved in settings.json as `look`; Classic stays the default.

## New in 0.1.0: First release

- Splits tracks into six WAV stems: Vocals, Drums, Bass, Guitar, Piano, Other.
- Two passes: BS-RoFormer for clean vocals, then Demucs 6-stem for the instruments. Stems add back up to the original.
- Burrow-style window: drag in tracks or folders, pick stems, watch progress per track, skip tracks already split.
- One-click setup and run scripts for Mac (Apple Silicon GPU) and Windows (NVIDIA GPU if present).
- Command line for batch jobs: `python burrow_splitter.py <folder> -o <output>`.

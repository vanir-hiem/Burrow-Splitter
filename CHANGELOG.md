# Changelog

## New in 0.9.0: Dark colours, slowly moving
- **Six dark gradients for Glass:** Noir is black with smoky grey light. Ember glows red from below, and Amber, Jade, Cobalt and Amethyst are the same in gold, green, blue and violet.
- **The colours drift slowly** in every look that has a gradient. "No movement" in Settings holds them still, and so does the computer's own setting for less movement.
- **Sunrise is easy to read.** Words, buttons and marks are deep plum on a paler sky, in place of orange on orange.
- **Looks are one drop-down list** again.

## New in 0.8.1: Your desktop stays yours
- **Fixed:** updating from inside the app no longer puts a new icon on your desktop. Only a first install adds one, so an icon you moved or deleted stays that way.

## New in 0.8.0: Colour behind Glass
- **Glass has colour.** It lies over a gradient you pick in **Settings**: Aurora, Sunset or Tide.
- **Clear glass** lets more of that colour through.
- Small print and marks in Glass are lighter, so they read easier.

## New in 0.7.0: A calmer look
- **The new Burrow look.** No boxes around everything and no pills: the page opens with a sentence that says how things stand, and the stems, the folder and the queue are plain rows under it. New typefaces come with the app.
- **Drop anywhere.** The whole window takes tracks and folders, so the drop box is gone.
- **Stems and MIDI are tick boxes,** and every song has a mark that shows whether it waits, works, is done or failed. Songs you add, remove or sort move to their place.
- **Two new looks, Burrow and Daylight.** A new install opens in Burrow with the magnetic pull off. Already have it? Your look, colour and other choices stay as they are.
- **Settings: "No movement"** stops everything that moves, and **"The thread's colour"** is the line under the stem you are looking at in the MIDI window. It replaces the outline's colour. Black and the old cyan now follow the look, because the line could not be seen on some looks.
- **Gone:** the outline around what you point at, and its wave.

## New in 0.6.0: BPM, key and MIDI
- **Every song you add gets its BPM and key,** shown as a Camelot code with the key's name (8A, A minor). It listens to 90 seconds from the middle of the song, on your own computer. Turn it off, or pick how the key looks, in **Settings**.
- **Click them to correct them:** halve or double the BPM, tap along to the beat, or pick another key.
- **"Check key"** means it is only a guess. The usual mix-up is a minor key and the major key with the same number (8A and 8B).
- **Saved inside the stems** as BPM and key tags, for DJ programs that read tags from WAV files. A "Check key" guess is saved once you confirm it. Your own songs are never changed, and stems you made earlier only change when you press Save.
- **Sort the queue** by BPM or key. Songs are still split in the order you added them.
- **MIDI from your stems.** Under **Stems**, choose Bass, Piano, Guitar or Vocals, and the notes are saved as `<Track name> - Bass.mid` next to the stem, at the song's BPM. Nothing is chosen at first.
- **The MIDI button** on a finished song shows the notes and plays them. Choose **Fewer**, **Normal** or **More** notes, or make MIDI from a stem you already have.
- MIDI follows the stem, so sound that leaked in from another instrument brings wrong notes with it. Guitar and piano have that most. A MIDI file you changed in another program is never written over.
- The first start after this update installs the splitting engine again (about 3 GB).

## New in 0.5.1: Steadier on a Mac
- **A graphics error no longer ends the split.** When a Mac's graphics chip fails ("Failed to created pipeline state object"), Splitter tries that track again. If it fails twice, it works on the processor until you reopen it. That is much slower, but it finishes.
- **One file window at a time.** Clicking Add tracks while the app was slow opened one window for every click.
- **Dropped files are found in more cases,** such as names with accents or a % sign. If a drop can't be used, the window now says so.
- **Details** on a failed track opens the full error, saved in `splitter.log` next to the settings. It stays on your computer.

## New in 0.5.0: Make it yours
- **Settings** (top right, it was called Look): the skin, the outline, its wave animation and colour, and the magnetic pull.
- **The outline and its wave are separate now.** Turn off Wave animation to keep a still outline.
- **A new install opens in Glass.** Already have it? Your look stays as it is.

## New in 0.4.0: Updates inside the app
- **Updates install from inside the app on Windows.** It looks for a new version when it opens. Press **Update** at the bottom: it downloads, is checked against its published SHA-256, installs, and the window opens again. The old installer is deleted. This is the last version you need to download yourself.
- It won't update in the middle of a split. On Mac, and when you run it from the folder, the button opens the download page.

## New in 0.3.0: One look for everything
- **The shared Burrow look.** Colours, buttons, cards and movement now come from [burrow-ui](https://github.com/vanir-hiem/burrow-ui), the same as the other Burrow apps. Press **Look** at the top right to choose from nine skins: Burrow Classic, Dark, Sunrise, Lilac, Dusk, Midnight, Glass, Paper and Notebook. The old Clear look is now Glass.
- **A wave outline and a magnetic feel.** A living outline follows whatever you point at, and buttons lean toward the pointer a little. Both have a switch under Look, where you can also pick the wave's colour. If your computer asks for less motion, everything stays still.
- **The window opens faster on Windows.** It could hang for a long time while starting.
- In a small window the queue no longer disappears; the window scrolls instead.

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

# PyInstaller recipe for the Burrow Splitter launcher (run from the repo root: pyinstaller launcher/burrow_splitter.spec).
# The launcher is small; the splitting engine is installed on first run (launcher/bootstrap.py). The app's own files travel inside it.
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
APP = [(str(ROOT / f), "app") for f in ("burrow_splitter.py", "burrow_splitter_gui.py", "song_info.py", "stem_notes.py", "updates.py", "requirements.txt", "VERSION")]
APP += [(str(ROOT / "ui"), "app/ui"), (str(ROOT / "basic_pitch"), "app/basic_pitch")]

a = Analysis([str(ROOT / "launcher" / "burrow_launcher.py")], pathex=[str(ROOT / "launcher")], datas=APP, excludes=["numpy", "torch", "webview"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Burrow Splitter", console=False,
          icon=str(ROOT / "launcher" / ("icon.icns" if sys.platform == "darwin" else "icon.ico")))
coll = COLLECT(exe, a.binaries, a.datas, name="Burrow Splitter")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Burrow Splitter.app", icon=str(ROOT / "launcher" / "icon.icns"), bundle_identifier="burrow.splitter",
                 info_plist={"CFBundleShortVersionString": (ROOT / "VERSION").read_text().strip(), "NSHighResolutionCapable": True})

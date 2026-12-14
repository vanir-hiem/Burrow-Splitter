"""First-run setup for the packaged Burrow Splitter (Windows installer, Mac app). Standard library only.

The download is small because the heavy parts (Python 3.12, PyTorch, the splitting engine) are installed once, on first
launch, into the user's own folder with uv. Later launches skip straight to the window. Nothing here needs admin rights.
"""
import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

APP = "Burrow Splitter"
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
UV_BASE = "https://github.com/astral-sh/uv/releases/latest/download/"
PYTHON = "3.12"


def data_dir() -> Path:
    if os.environ.get("BURROW_SPLITTER_HOME"):
        return Path(os.environ["BURROW_SPLITTER_HOME"])
    if WIN:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP
    if MAC:
        return Path.home() / "Library" / "Application Support" / APP
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP


def app_dir() -> Path:
    """Where burrow_splitter_gui.py, burrow_splitter.py, ui/ and requirements.txt are (bundled next to the launcher)."""
    if os.environ.get("BURROW_SPLITTER_APP"):  # for tests
        return Path(os.environ["BURROW_SPLITTER_APP"])
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "app"
    return Path(__file__).resolve().parent.parent


def uv_asset() -> str:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if WIN:
        return "uv-aarch64-pc-windows-msvc.zip" if arm else "uv-x86_64-pc-windows-msvc.zip"
    if MAC:
        return "uv-aarch64-apple-darwin.tar.gz" if arm else "uv-x86_64-apple-darwin.tar.gz"
    return "uv-aarch64-unknown-linux-gnu.tar.gz" if arm else "uv-x86_64-unknown-linux-gnu.tar.gz"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Burrow-Splitter-setup"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def ensure_uv(data: Path, say) -> Path:
    exe = data / "bin" / ("uv.exe" if WIN else "uv")
    if exe.exists():
        return exe
    asset = uv_asset()
    say("Downloading the Python manager (uv)...")
    blob = _get(UV_BASE + asset)
    want = _get(UV_BASE + asset + ".sha256").decode().split()[0].lower()
    if hashlib.sha256(blob).hexdigest() != want:
        raise RuntimeError("The uv download did not match its checksum. Check your internet connection and try again.")
    exe.parent.mkdir(parents=True, exist_ok=True)
    name = exe.name
    if asset.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            member = next(n for n in z.namelist() if Path(n).name == name)
            exe.write_bytes(z.read(member))
    else:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
            member = next(m for m in t.getmembers() if Path(m.name).name == name and m.isfile())
            exe.write_bytes(t.extractfile(member).read())
    exe.chmod(0o755)
    return exe


def venv_python(data: Path, gui: bool = False) -> Path:
    if WIN:
        return data / "env" / "Scripts" / ("pythonw.exe" if gui else "python.exe")
    return data / "env" / "bin" / "python"


def _run(cmd, say, env=None, log=None):
    """Runs a command, sends each output line to say(), keeps the tail for error messages. Raises on failure."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env, creationflags=flags)
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if not line:
            continue
        tail.append(line)
        tail = tail[-40:]
        if log:
            log.write(line + "\n")
        say(line)
    if p.wait() != 0:
        raise RuntimeError("Setup step failed:\n" + "\n".join(tail[-12:]))


def wanted_stamp(app: Path) -> str:
    return hashlib.sha256((app / "requirements.txt").read_bytes()).hexdigest() + "|" + PYTHON + "|" + platform.machine()


def is_ready(data: Path, app: Path) -> bool:
    stamp = data / "env" / ".burrow-installed"
    try:
        return stamp.read_text().strip() == wanted_stamp(app) and venv_python(data).exists()
    except OSError:
        return False


def setup(data: Path, app: Path, say) -> Path:
    """Installs (or repairs, or updates) the engine. Returns the Python to run the window with."""
    data.mkdir(parents=True, exist_ok=True)
    if is_ready(data, app):
        return venv_python(data, gui=True)
    uv = ensure_uv(data, say)
    env = {**os.environ, "UV_CACHE_DIR": str(data / "cache"), "UV_PYTHON_INSTALL_DIR": str(data / "python"), "UV_NO_PROGRESS": "1"}
    with open(data / "setup.log", "a", encoding="utf-8") as log:
        shutil.rmtree(data / "env", ignore_errors=True)
        say("Getting Python " + PYTHON + "...")
        _run([uv, "venv", "--python", PYTHON, data / "env"], say, env, log)
        say("Installing the splitting engine. This is the long step: about 3 GB the first time...")
        _run([uv, "pip", "install", "--python", venv_python(data), "--torch-backend", "auto", "-r", app / "requirements.txt"], say, env, log)
    (data / "env" / ".burrow-installed").write_text(wanted_stamp(app))
    shutil.rmtree(data / "cache", ignore_errors=True)  # the wheels are installed; keep the disk tidy
    return venv_python(data, gui=True)


def launch(data: Path, app: Path, py: Path):
    """Starts the Burrow Splitter window and returns the process."""
    env = {**os.environ, "BURROW_SPLITTER_HOME": str(data)}
    return subprocess.Popen([str(py), str(app / "burrow_splitter_gui.py")], cwd=str(app), env=env)

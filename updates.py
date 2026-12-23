"""New versions of Burrow Splitter, from its own GitHub releases. Standard library only.

check() only looks. install() runs when the person presses Update: it downloads the Windows installer, starts it only if
it matches the SHA-256 published with the release, and the installer opens the app again.
"""
import hashlib
import json
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

REPO = "vanir-hiem/Burrow-Splitter"
PAGE = f"https://github.com/{REPO}/releases/latest"
FILES = f"https://github.com/{REPO}/releases/download/"


def _open(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Burrow-Splitter-update"}), timeout=timeout)


def newer(a, b):
    a, b = (re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", x or "") for x in (a, b))
    return bool(a and b) and tuple(map(int, a.groups())) > tuple(map(int, b.groups()))


def check(version):
    """The newest release as {version, exe, sums}, or None when this is the newest. exe and sums are links, or None."""
    with _open(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
        rel = json.load(r)
    if not newer(rel.get("tag_name"), version):
        return None
    v = rel["tag_name"].lstrip("v")
    links = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if a["browser_download_url"].startswith(FILES)}
    return {"version": v, "exe": links.get(f"Burrow-Splitter-Setup-{v}.exe"), "sums": links.get(f"SHA256SUMS-{v}.txt")}


def install(rel, folder: Path, say):
    """Downloads into folder, checks it and starts the installer. Raises RuntimeError with words for the person."""
    if not (rel["exe"] and rel["sums"]):
        raise RuntimeError("This version's installer isn't up yet. Try again later.")
    name = rel["exe"].rsplit("/", 1)[1]
    with _open(rel["sums"]) as r:
        want = {p[1].lstrip("*"): p[0].lower() for p in (line.split() for line in r.read().decode().splitlines()) if len(p) == 2}.get(name)
    if not want:
        raise RuntimeError("This release has no checksum, so it won't be installed.")
    folder.mkdir(parents=True, exist_ok=True)
    part, digest, got = folder / f"{name}.part", hashlib.sha256(), 0
    with _open(rel["exe"]) as r, open(part, "wb") as out:
        size = int(r.headers.get("Content-Length") or 0)
        while chunk := r.read(1 << 18):
            out.write(chunk)
            digest.update(chunk)
            got += len(chunk)
            if size:
                say(f"Downloading {rel['version']}: {got * 100 // size}%")
    if digest.hexdigest() != want:
        part.unlink()
        raise RuntimeError("The download doesn't match its checksum, so it wasn't installed. Try again.")
    exe = part.replace(folder / name)
    subprocess.Popen([str(exe), "/S"], cwd=str(folder), creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


def tidy(folder: Path):
    """Old installers are never needed again."""
    shutil.rmtree(folder, ignore_errors=True)

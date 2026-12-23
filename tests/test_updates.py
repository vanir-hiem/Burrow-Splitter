"""Updates: what counts as newer, and that only a file matching its published checksum is ever started."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import updates  # noqa: E402

NAME, BYTES = "Burrow-Splitter-Setup-1.10.0.exe", b"installer"
SUM = hashlib.sha256(BYTES).hexdigest()


class Reply(io.BytesIO):
    headers = {"Content-Length": str(len(BYTES))}


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "updates"

    def web(self, sums=f"{'0' * 64}  other.dmg\n{SUM}  {NAME}\n", base=updates.FILES + "v1.10.0/", tag="v1.10.0"):
        rel = {"tag_name": tag, "assets": [{"name": n, "browser_download_url": base + n} for n in (NAME, "SHA256SUMS-1.10.0.txt")]}
        return mock.patch.object(updates, "_open", lambda url, timeout=0: Reply(
            json.dumps(rel).encode() if "api.github.com" in url else BYTES if url.endswith(".exe") else sums.encode()))

    def test_versions_compare_as_numbers(self):
        self.assertTrue(updates.newer("v1.10.0", "1.9.9"))
        for a, b in (("1.9.0", "1.9.0"), ("latest", "1.0.0"), (None, "1.0.0")):
            self.assertFalse(updates.newer(a, b))

    def test_a_good_download_starts_once_and_is_tidied(self):
        with self.web(), mock.patch.object(updates.subprocess, "Popen") as run:
            said = []
            updates.install(updates.check("1.9.0"), self.folder, said.append)
        self.assertEqual(run.call_args.args[0], [str(self.folder / NAME), "/S"])
        self.assertEqual(said[-1], "Downloading 1.10.0: 100%")
        updates.tidy(self.folder)
        self.assertFalse(self.folder.exists())

    def test_anything_else_never_runs(self):
        for bad in ({"sums": f"{'0' * 64}  {NAME}"}, {"sums": ""}, {"base": "https://evil.example/"}):
            with self.subTest(bad), self.web(**bad), mock.patch.object(updates.subprocess, "Popen") as run:
                with self.assertRaises(RuntimeError):
                    updates.install(updates.check("1.9.0"), self.folder, lambda m: None)
                run.assert_not_called()

    def test_the_newest_version_has_nothing_to_offer(self):
        with self.web(tag="v1.9.0"):
            self.assertIsNone(updates.check("1.9.0"))


if __name__ == "__main__":
    unittest.main()

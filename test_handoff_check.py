import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from handoff_check import create_manifest, inventory, read_manifest, verify


def cli(*args):
    return subprocess.run([sys.executable, str(Path(__file__).with_name("handoff_check.py")), *args],
                          capture_output=True, text=True)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.folder = self.base / "delivery"
        self.folder.mkdir()
        self.manifest = self.folder / "manifest.json"

    def test_round_trip_is_relocatable_and_excludes_own_manifest(self):
        nested = self.folder / "图纸 A"
        nested.mkdir()
        (nested / "rev.txt").write_bytes(b"abc")
        (self.folder / ".note").write_bytes(b"")
        self.assertEqual(create_manifest(self.folder, self.manifest), 2)
        payload = read_manifest(self.manifest)
        self.assertEqual(payload["图纸 A/rev.txt"], hashlib.sha256(b"abc").hexdigest())
        self.assertEqual(payload[".note"], hashlib.sha256(b"").hexdigest())
        self.assertNotIn(str(self.base), self.manifest.read_text(encoding="utf-8"))
        copy = self.base / "copy"
        shutil.copytree(self.folder, copy)
        self.assertFalse(any(verify(copy, copy / "manifest.json")[0].values()))

    def test_same_size_and_mtime_edits_are_detected(self):
        part = self.folder / "part.txt"
        part.write_bytes(b"old")
        (self.folder / "gone.txt").write_bytes(b"")
        create_manifest(self.folder, self.manifest)
        stamp = part.stat()
        part.write_bytes(b"new")
        os.utime(part, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        (self.folder / "gone.txt").unlink()
        (self.folder / "extra.txt").write_bytes(b"")
        self.assertEqual(verify(self.folder, self.manifest)[0],
                         {"added": ["extra.txt"], "changed": ["part.txt"], "missing": ["gone.txt"]})

    def test_external_manifests_are_deterministic_and_no_clobber(self):
        (self.folder / "empty.txt").touch()
        a, b = self.base / "a.json", self.base / "b.json"
        create_manifest(self.folder, a)
        create_manifest(self.folder, b)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        content = a.read_bytes()
        with self.assertRaises(ValueError):
            create_manifest(self.folder, a)
        self.assertEqual(a.read_bytes(), content)

    def test_rejects_malformed_and_duplicate_manifest_entries(self):
        good = {"version": 1, "algorithm": "sha256", "files": {}}
        for patch in ({"version": True}, {"algorithm": "md5"}, {"files": []},
                      {"files": {"a": "invalid"}}, {"files": {"../escape": "f" * 64}},
                      {"files": {"C:/outside": "0" * 64}}):
            self.manifest.write_text(json.dumps(good | patch), encoding="utf-8")
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                read_manifest(self.manifest)
        self.manifest.write_text('{"version":1,"algorithm":"sha256","files":{},"files":{}}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_manifest(self.manifest)

    def test_links_do_not_extend_the_delivery_folder(self):
        outside = self.base / "outside"
        outside.mkdir()
        try:
            (self.folder / "linked").symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            if os.name != "nt":
                self.skipTest(f"symlinks unavailable: {exc}")
            # Creating a junction exercises the reparse-point check without elevation.
            from _winapi import CreateJunction
            CreateJunction(str(outside), str(self.folder / "linked"))
        with self.assertRaises(ValueError):
            inventory(self.folder)

    def test_cli_create_verify_and_failure_codes(self):
        created = cli("create", self.folder, self.manifest, "--json")
        self.assertEqual((created.returncode, json.loads(created.stdout)), (0, {"files": 0}))
        self.assertEqual(cli("verify", self.folder, self.manifest).returncode, 0)
        (self.folder / "extra.txt").touch()
        changed = cli("--json", "verify", self.folder, self.manifest)
        self.assertEqual(changed.returncode, 1)
        self.assertEqual(json.loads(changed.stdout)["added"], ["extra.txt"])
        self.assertEqual(cli("create", self.folder, self.manifest).returncode, 2)
        self.assertEqual(cli("verify", self.folder, self.base / "absent").returncode, 2)
        self.assertEqual(cli("--demo").returncode, 0)


if __name__ == "__main__":
    unittest.main()

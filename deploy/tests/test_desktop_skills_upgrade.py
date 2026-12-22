"""Desktop upgrade invariants. No Docker or installed state required."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

RUNTIME = Path(__file__).resolve().parents[2] / "apps/desktop/runtime"
sys.path.insert(0, str(RUNTIME))
import copy_volume


class DesktopSkillsTests(unittest.TestCase):
    def test_pins_are_independent_and_only_expected_services_change(self):
        def read(name):
            return json.loads((RUNTIME / name).read_bytes())
        original = read("profile.json")
        candidate = read("profile-skills.json")
        providers = read("profile-providers.json")
        self.assertNotIn("optionalProfiles", candidate)
        extra = read("profile-provider-skills.json")
        self.assertEqual(extra["optionalProfiles"], ["graph", "light", "matrix"])
        self.assertEqual(extra["optionalProfiles"], providers["optionalProfiles"])
        self.assertEqual(extra["images"].keys(), candidate["images"].keys())
        self.assertEqual([k for k in candidate["images"] if candidate["images"][k] != extra["images"][k]],
                         ["tutor-core-api"])
        self.assertIs(extra["publicRedistributionCleared"], False)
        self.assertIs(extra["archive"]["allImageConfigsAndOciBlobsVerified"], True)
        self.assertEqual(extra["recipes"].keys(), candidate["recipes"].keys())
        self.assertNotEqual(extra["archive"]["sha256"], providers["archive"]["sha256"])
        self.assertEqual(candidate["scope"], "private-local-personal-only")
        self.assertIs(candidate["publicRedistributionCleared"], False)
        self.assertIs(candidate["archive"]["allImageConfigsAndOciBlobsVerified"], True)
        self.assertRegex(candidate["archive"]["sha256"], "^[a-f0-9]{64}$")
        self.assertEqual(set(candidate["recipes"]), {"windows", "macos"})
        self.assertEqual(set(original["images"]), set(candidate["images"]))
        self.assertEqual({key for key, old in original["images"].items() if candidate["images"][key] != old},
                         {"gateway", "shell", "classroom", "tutor-core-api", "caddy"})

    def test_nonempty_and_shared_paths_are_never_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, new = root / "old", root / "new"
            old.mkdir()
            new.mkdir()
            with self.assertRaises(ValueError):
                copy_volume.run(old, old, "copy")
            (old / "a").write_bytes(b"before")
            (new / "other").write_bytes(b"retained")
            with self.assertRaises(ValueError):
                copy_volume.run(old, new, "copy")
            self.assertEqual((new / "other").read_bytes(), b"retained")
            self.assertGreaterEqual(copy_volume.run(old, new, "measure"), 8192)

    def test_equal_size_edit_and_missing_data_fail_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old"
            new = Path(tmp) / "new"
            old.mkdir()
            new.mkdir()
            target = old / "text"
            target.write_bytes(b"before")
            before = copy_volume.run(old, new, "fingerprint")
            when = target.stat().st_mtime_ns
            target.write_bytes(b"edited")
            os.utime(target, ns=(when, when))
            self.assertNotEqual(before, copy_volume.run(old, new, "fingerprint"))
            with patch.object(copy_volume.subprocess, "run"):
                with self.assertRaisesRegex(ValueError, "changed"):
                    copy_volume.run(old, new, "copy")

    @unittest.skipUnless(sys.platform == "linux", "The actual volume helper runs under Linux")
    def test_links_preserved_and_named_pipes_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old"
            new = Path(tmp) / "new"
            old.mkdir()
            new.mkdir()
            (old / "text").write_bytes(b"data")
            os.link(old / "text", old / "second")
            (old / "outside").symlink_to("../absent")
            self.assertEqual(copy_volume.run(old, new, "copy"), "verified")
            self.assertTrue((new / "text").samefile(new / "second"))
            self.assertEqual(os.readlink(new / "outside"), "../absent")
            os.mkfifo(old / "pipe")
            with self.assertRaises(ValueError):
                copy_volume.run(old, new, "measure")

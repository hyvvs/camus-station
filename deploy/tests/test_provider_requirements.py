"""Contract tests for the offline provider compatibility report."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from report_provider_requirements import compare, overlay, requirements


class ProviderRequirementsTests(unittest.TestCase):
    def test_follow_requested_extras_and_target_environment(self):
        packages = {
            "consumer": ("1", ["Core_Client[media]", "linux-only; sys_platform == 'linux'"]),
            "core-client": ("2", ["codec; extra == 'media'", "unused; extra == 'dev'", "consumer"]),
        }
        self.assertEqual(requirements(packages, {"sys_platform": "win32"}), {"core-client requires codec (missing)"})

    def test_isolated_downgrade_can_break_an_existing_consumer(self):
        base = {"app": ("1", ["retry>=3", "preexisting"]), "retry": ("3", [])}
        candidate = {"sdk": ("1", ["retry<3"]), "retry": ("2", [])}
        kept, replaced, changes = compare(base, candidate, {}, ["sdk", "feature>=2"])
        self.assertEqual(kept, {"sdk requires retry<3 (3)", "camus-feature requires feature>=2 (missing)"})
        self.assertEqual(replaced, {"app requires retry>=3 (2)", "camus-feature requires feature>=2 (missing)"})
        self.assertEqual(changes, {"retry": ("3", "2")})

    def test_verify_digest_and_target_before_reporting(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp).resolve()
            file = cache / "matrix" / "sample-1-py3-none-any.whl"
            file.parent.mkdir()
            with ZipFile(file, "w") as archive:
                archive.writestr("sample-1.dist-info/METADATA", "Name: sample\nVersion: 1\nRequires-Python: >=3.11\n")
            lock = {"matrix": {file.name: [hashlib.sha256(file.read_bytes()).hexdigest(), "MIT"]}}
            args = (cache, lock, "matrix", {"py3-none-any"})
            self.assertEqual(overlay(*args, {"python_full_version": "3.11.0"}), {"sample": ("1", [])})
            with self.assertRaisesRegex(ValueError, "Incompatible"):
                overlay(*args, {"python_full_version": "3.10.0"})
            file.write_bytes(b"unexpected content")
            with self.assertRaisesRegex(ValueError, "Unverified"):
                overlay(*args, {"python_full_version": "3.11.0"})

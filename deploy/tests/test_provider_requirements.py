"""Contract tests for the offline provider compatibility report."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from report_provider_requirements import compare, groups_for, overlay, requirements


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

    def test_complete_graph_profile_is_opt_in_and_never_merged_with_matrix(self):
        lock = json.loads(Path(__file__).with_name("optional-provider-wheels.json").read_bytes())
        self.assertEqual(groups_for("graph"), ("graph", "arrow"))
        self.assertEqual(groups_for("graph", True), ("graph", "arrow", "graph-runtime"))
        for profile in ("matrix", "light"):
            self.assertEqual(groups_for(profile, True), (profile,))
        self.assertEqual(len(lock["graph-runtime"]), 31)
        self.assertTrue(any(f.startswith("aiofiles-24.") for f in lock["matrix"]))
        self.assertTrue(any(f.startswith("aiofiles-25.") for f in lock["graph"]))
        self.assertNotEqual(requirements({"matrix": ("1", ["aiofiles~=24.1"]),
                                          "graph": ("1", ["aiofiles~=25.1"]),
                                          "aiofiles": ("25.1.0", [])}, {}), set())

    def test_graph_sdk_change_needs_compatible_agent_and_openai_together(self):
        base = {"agent": ("2", ["openai>=3"]), "openai": ("3", [])}
        sdk = {"sdk": ("1", ["openai<3"]), "openai": ("2", [])}
        keep, change, _ = compare(base, sdk, {}, ["sdk"])
        self.assertEqual(keep, {"sdk requires openai<3 (3)"})
        self.assertEqual(change, {"agent requires openai>=3 (2)"})
        sdk["agent"] = ("1", ["openai>=2,<3"])
        self.assertEqual(compare(base, sdk, {}, ["sdk"])[1], set())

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

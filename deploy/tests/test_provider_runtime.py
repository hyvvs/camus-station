"""Host-only checks of provider packaging, pinning and private pipe behavior."""
import asyncio
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "deploy"))
import build_provider_runtime as runtime

spec = importlib.util.spec_from_file_location("camus_worker", ROOT / "services/provider-workers/worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class Packaging(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cache = self.root / "cache"
        self.dest = self.root / "dest"
        (self.cache / "matrix").mkdir(parents=True)
        (self.root / "deploy/tests").mkdir(parents=True)
        (self.root / ".phase0-artifacts").mkdir()
        mapping = patch.object(runtime, "ROOT", self.root)
        mapping.start()
        self.addCleanup(mapping.stop)

    def lock(self, name):
        self.lockfile = self.root / "deploy/tests/optional-provider-wheels.json"
        self.lockfile.write_text(json.dumps({"matrix": {
            name: [hashlib.sha256(b"test").hexdigest(), "MIT"]}}))

    def test_strict_build_context(self):
        self.lock("ok.whl")
        (self.cache / "matrix/ok.whl").write_bytes(b"test")
        (self.cache / "matrix/extra.whl").write_bytes(b"extra")
        (self.cache / "private.env").write_bytes(b"fixture")
        runtime.stage(self.cache.resolve(), self.dest, {"matrix"})
        self.assertEqual({f.name for f in self.dest.rglob("*") if f.is_file()},
                         {"ok.whl", "manifest.json", "install.py", "Dockerfile"})

    def test_changed_wheel_fails_before_build(self):
        self.lock("bad.whl")
        (self.cache / "matrix/bad.whl").write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "Unverified"):
            runtime.stage(self.cache.resolve(), self.dest, {"matrix"})

    def test_path_escape(self):
        self.lock("../elsewhere.whl")
        with self.assertRaisesRegex(ValueError, "wheel lock"):
            runtime.stage(self.cache.resolve(), self.dest, {"matrix"})

    def test_immutable_receipt_and_narrow_config(self):
        image = "sha256:" + "a" * 64
        service = {"command": ["python","-m","uvicorn","camus_tutor:app","--workers","1"],
                   "volumes": ["data:/app/data"], "environment": {"PYTHONPATH":"/bridge:/app"}}
        original = deepcopy(service)
        with self.assertRaises(ValueError):
            runtime.configure(service, "latest")
        with patch.object(runtime, "inputs", return_value={"source":"hash"}):
            filename = self.root / ".phase0-artifacts" / ("providers-"+"a"*64+".json")
            receipt = {"base": runtime.API_IMAGE, "image": image, "inputs": {},
                       "scope": "private-local-personal-only", "profiles":["matrix"]}
            filename.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Rebuild"):
                runtime.configure(service, image)
            self.assertEqual(service, original)
            receipt["inputs"] = {"source":"hash"}
            filename.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Rebuild"):
                runtime.configure(service, image)
            receipt["chatHooks"] = runtime.chat_hooks()
            filename.write_text(json.dumps(receipt))
            for profiles in ([], ["unreviewed"]):
                filename.write_text(json.dumps({**receipt, "profiles": profiles}))
                with self.assertRaisesRegex(ValueError, "provider profile"):
                    runtime.configure(service, image)
                self.assertEqual(service, original)
            filename.write_text(json.dumps(receipt))
            runtime.configure(service, image)
            self.assertEqual(service["volumes"], original["volumes"])
            self.assertEqual(service["environment"], original["environment"])
            self.assertEqual(service["command"][-2:], ["--workers","1"])
            self.assertIn("camus_providers:app", service["command"])

    def test_isolated_checks_preserve_runtime_boundaries(self):
        import provider_test_image as runner

        def command(*args, bridge=False):
            with patch.object(sys, "argv", ["check", *args]):
                cmd = runner.isolated_python("pass", bridge=bridge)
            for flag in ("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL", "--rm"):
                self.assertIn(flag, cmd)
            return cmd

        self.assertNotIn("--mount", command())
        source = command(bridge=True)
        self.assertIn("target=/bridge,readonly", source[source.index("--mount") + 1])
        with patch.object(runner, "ROOT", self.root):
            candidate = self.root / ".phase0-artifacts/desktop-runtime-candidate.private.json"
            candidate.write_text(json.dumps({
                "scope": "private-local-personal-only", "images": {"tutor": {"image": "latest"}}
            }))
            with self.assertRaisesRegex(ValueError, "Review updated"):
                command("--packaged")

        image = "sha256:" + "a" * 64
        receipt = {"image": image, "profiles": ["matrix"]}
        with patch.object(runtime, "verified_receipt", return_value=receipt):
            with self.assertRaisesRegex(ValueError, "all three"):
                command("--providers", image)
            receipt["profiles"] = ["graph", "light", "matrix"]
            optional = command("--providers", image, bridge=True)
            self.assertNotIn("--mount", optional)
            self.assertIn(image, optional)
            self.assertEqual(optional[-1], "import camus_providers\npass")

    def test_registry_components_are_distinct_from_installed_distributions(self):
        from check_native_profiles import compare_packages
        package = {"name":"Matrix_Nio", "versionInfo":"1", "licenseDeclared":"NOASSERTION",
                   "externalRefs":[{"referenceType":"purl", "referenceLocator":"pkg:pypi/matrix-nio@1"}]}
        npm = {"name":"other", "licenseDeclared":"LGPL-3.0-only", "externalRefs":[
               {"referenceType":"purl", "referenceLocator":"pkg:npm/other"}]}
        with self.assertRaisesRegex(ValueError, "No Python inventory"):
            compare_packages([npm], {})
        stats = compare_packages([npm,package,package,dict(package,versionInfo="2")],
                                 {"matrix-nio":("1",[])})
        self.assertEqual(stats["records"], 4)
        self.assertEqual(stats["pythonNameVersions"], 2)
        self.assertEqual(stats["otherComponents"], 0)
        self.assertEqual(stats["otherVersions"], 1)
        self.assertEqual(stats["unlistedWorkers"], ["graphrag","lightrag-hku"])
        self.assertEqual(stats["declaredWithGPL"], 1)
        self.assertEqual(stats["declaredNoAssertion"], 3)

    def test_pipe_is_bounded_and_rejects_non_json(self):
        with patch.object(worker, "LIMIT", 20):
            with self.assertRaises(ValueError):
                worker.frame({"argument":"x"*20})
        with self.assertRaises(ValueError):
            worker.frame({"number":float("inf")})
        with self.assertRaises(TypeError):
            worker.frame({"function":print})
        self.assertFalse(worker.enabled("../graph"))

    def test_no_worker_by_default(self):
        with patch.object(worker, "ROOT", self.root):
            for name in runtime.GROUPS:
                with self.assertRaises(worker.WorkerError):
                    asyncio.run(worker.Worker(name).open())


if __name__ == "__main__":
    unittest.main()

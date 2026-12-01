"""Integrity and containment checks for the reviewed offline wheel inputs."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("knowledge_inputs", Path(__file__).parents[1] / "prepare_knowledge_context.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReviewedWheelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.body = b"synthetic reviewed wheel"
        self.digest = hashlib.sha256(self.body).hexdigest()
        (self.root / "pdfminer_six-1-py3-none-any.whl").write_bytes(self.body)
        self.row = {"name":"pdfminer.six", "version":"1", "wheel":"pdfminer_six-1-py3-none-any.whl", "sha256":self.digest}
        self.lock = "pdfminer-six==1 --hash=sha256:" + self.digest

    def read(self, row=None, lock=None):
        return module.reviewed_wheels(self.root, {"packages":[row or self.row]}, lock or self.lock)

    def test_exact_hash_and_pep503_identity(self):
        self.assertEqual(self.read()["pdfminer-six"]["sha256"], self.digest)

    def test_tampered_download_is_rejected(self):
        (self.root / self.row["wheel"]).write_bytes(b"changed downloaded bytes")
        with self.assertRaisesRegex(ValueError, "modified"): self.read()

    def test_parent_and_windows_paths_are_rejected(self):
        for name in ("../outside.whl", "C:\\outside.whl", "nested/file.whl"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "basename"):
                self.read({**self.row,"wheel":name})

    def test_unreviewed_lock_dependency_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"unreviewed"):
            self.read(lock=self.lock + "\nother==2 --hash=sha256:" + self.digest)

    def test_version_drift_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"disagree"):
            self.read({**self.row,"version":"2"})

    def test_duplicate_pins_are_rejected(self):
        with self.assertRaisesRegex(ValueError,"unique"):
            self.read(lock=self.lock + "\n" + self.lock)


if __name__ == "__main__":
    unittest.main()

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


class VersionedEvidenceTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[2]

    def test_document_notice_bytes(self):
        import json
        data = json.loads((self.root / "docs/execution/native-knowledge-notices.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((self.root / data["noticeFile"]).read_bytes()).hexdigest(), data["noticeFileSha256"])

    def test_service_notice_bytes(self):
        import json
        data = json.loads((self.root / "docs/execution/native-services-candidate.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((self.root / "docs/licenses/native-services/NOTICES.txt").read_bytes()).hexdigest(), data["noticeSha256"])

    def test_system_copyright_bytes(self):
        import json
        data = json.loads((self.root / "docs/execution/native-test-system-candidate.json").read_text(encoding="utf-8"))
        for row in data["packages"]:
            with self.subTest(package=row["package"]):
                file = self.root / "docs/licenses/native-test-system" / (row["package"] + "-copyright")
                self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), row["copyrightSha256"])

    def test_liteparse_original_notices(self):
        import json
        data = json.loads((self.root / "docs/execution/native-liteparse-candidate.json").read_text(encoding="utf-8"))
        for name, digest in data["noticeFiles"].items():
            with self.subTest(notice=name):
                self.assertEqual(hashlib.sha256((self.root / "docs/licenses/native-liteparse" / name).read_bytes()).hexdigest(), digest)

    def test_office_original_notice_offsets_and_shared_texts(self):
        import json
        data = json.loads((self.root / "docs/execution/native-office-candidate.json").read_text(encoding="utf-8"))
        notices = data["notices"]
        body = (self.root / notices["file"]).read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(), notices["sha256"])
        for digest, row in notices["originalCopyrights"].items():
            with self.subTest(notice=digest):
                self.assertEqual(hashlib.sha256(body[row["offset"]:row["offset"]+row["bytes"]]).hexdigest(), digest)
        for row in notices["commonLicenseFiles"].values():
            with self.subTest(common=row["file"]):
                self.assertEqual(hashlib.sha256((self.root / "docs/licenses/native-office" / row["file"]).read_bytes()).hexdigest(), row["sha256"])
        self.assertEqual(hashlib.sha256((self.root / "docs/licenses/native-office/tessdata-best-LICENSE").read_bytes()).hexdigest(), data["ocr"]["assets"]["LICENSE"]["sha256"])

    def test_office_exact_metadata_correspondence(self):
        import json
        data = json.loads((self.root / "docs/execution/native-office-candidate.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["packages"]), 135)
        self.assertEqual(len({p["package"] for p in data["packages"]}), 135)
        for key, file in [("metadataSha256", "native-office-package-metadata.txt"), ("simulationSha256", "native-office-simulation.log")]:
            self.assertEqual(hashlib.sha256((self.root / "docs/execution" / file).read_bytes()).hexdigest(), data["aptReview"][key])
        for row in data["packages"]:
            self.assertIn(row["copyrightSha256"], data["notices"]["originalCopyrights"])
            self.assertTrue(row["archiveUrl"].startswith("https://deb.debian.org/"))
        self.assertEqual(sum(p["bytes"] for p in data["packages"]), data["archiveBytes"])

    def test_original_packaged_web_notices_and_fonts(self):
        import json
        folder = self.root / "docs/licenses/native-web"
        notices = json.loads((folder / "notice-manifest.json").read_text(encoding="utf-8"))
        body = (folder / "NOTICES.txt").read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(), notices["sha256"])
        self.assertEqual(len(notices["entries"]), 1115)
        for row in notices["entries"]:
            with self.subTest(notice=row["name"]):
                self.assertEqual(hashlib.sha256(body[row["offset"]:row["offset"]+row["bytes"]]).hexdigest(), row["sha256"])
        fonts = json.loads((folder / "font-source-licenses.json").read_text(encoding="utf-8"))
        for name,row in fonts["originalNotices"].items():
            with self.subTest(font=name):
                self.assertEqual(hashlib.sha256((folder / (name+"-OFL.txt")).read_bytes()).hexdigest(), row["sha256"])

    def test_production_receipt_bytes(self):
        import json
        for name in ("2026-12-01-native-documents", "2026-12-01-native-services", "2026-12-02-native-liteparse", "2026-12-02-native-web"):
            folder = self.root / "docs/qa" / name
            data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            for name, digest in data["evidenceHashes"].items():
                with self.subTest(folder=folder.name, receipt=name):
                    self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()

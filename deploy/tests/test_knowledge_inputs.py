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


class RemainingEngineInputGuardTests(unittest.TestCase):
    def setUp(self):
        import json
        from unittest.mock import patch
        location = Path(__file__).parents[1] / "install_native_final_engines.py"
        spec = importlib.util.spec_from_file_location("remaining_engine_inputs", location)
        self.engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.engine)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.addCleanup(patch.stopall)
        patch.object(self.engine, "SOURCE", self.root).start()
        self.record = {"ownerApproval":{"response":self.engine.APPROVAL}}
        self.inputs = {"localPersonalUseOnly":True, "modules":self.engine.MODULES, "files":{}, "artifacts":{}}
        self.write = lambda name, data: (self.root/name).write_text(json.dumps(data), encoding="utf-8")
        self.write("dependency-inputs.json", self.record)
        self.write("source-inputs.json", self.inputs)

    def test_exact_recorded_scope_is_required_before_any_build(self):
        self.engine.verify_inputs()
        self.write("dependency-inputs.json", {"ownerApproval":{"response":"earlier unrelated approval"}})
        with self.assertRaisesRegex(RuntimeError, "approval required"):
            self.engine.verify_inputs()

    def test_changed_reviewed_artifact_is_rejected(self):
        (self.root/"artifact.whl").write_bytes(b"reviewed")
        self.inputs["artifacts"]["artifact.whl"] = hashlib.sha256(b"reviewed").hexdigest()
        self.write("source-inputs.json", self.inputs)
        self.engine.verify_inputs()
        (self.root/"artifact.whl").write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "input changed"):
            self.engine.verify_inputs()

    def test_outside_context_and_unapproved_module_sets_are_rejected(self):
        self.inputs["artifacts"]["../outside.whl"] = "0" * 64
        self.write("source-inputs.json", self.inputs)
        with self.assertRaisesRegex(RuntimeError, "input changed"):
            self.engine.verify_inputs()
        self.inputs["artifacts"] = {}
        self.inputs["modules"] = ["arbitrary-module"]
        self.write("source-inputs.json", self.inputs)
        with self.assertRaisesRegex(RuntimeError, "approval required"):
            self.engine.verify_inputs()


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

    def test_remaining_engine_review_preserves_original_notice_bytes(self):
        import json
        folder = self.root / "docs/licenses/native-final-engines"
        data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        files = set()
        for row in data["noticeSources"]:
            with self.subTest(artifact=row["artifact"], member=row["member"]):
                file = (folder / row["file"]).resolve()
                self.assertTrue(file.is_relative_to(folder.resolve()))
                body = file.read_bytes()
                self.assertEqual(len(body), row["bytes"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), row["sha256"])
                files.add(row["file"])
        self.assertEqual(len(files), data["uniqueFiles"])

    def test_remaining_engine_candidate_corresponds_to_signed_metadata_and_native_lock(self):
        import json
        data = json.loads((self.root / "docs/execution/native-final-engines-candidate.json").read_text(encoding="utf-8"))
        qa = self.root / "docs/qa/2026-12-02-native-engine-review"
        paragraphs = "\n\n".join((qa / name).read_text(encoding="utf-8") for name in ("system-package-metadata.txt", "ninja-package-metadata.txt"))
        packages = {}
        for paragraph in paragraphs.split("\n\n"):
            fields = dict(line.split(": ", 1) for line in paragraph.splitlines() if ": " in line and not line.startswith(" "))
            if "Package" in fields and "SHA256" in fields:
                packages[(fields["Package"], fields["Version"], fields["Architecture"])] = fields
        for row in data["systemPackages"]:
            with self.subTest(package=row["package"]):
                fields = packages[(row["package"], row["version"], row["architecture"])]
                self.assertEqual(fields["SHA256"], row["sha256"])
                self.assertEqual(int(fields["Size"]), row["bytes"])
                self.assertEqual(fields["Filename"], row["filename"])
        self.assertEqual(len(data["systemPackages"]), data["systemCounts"]["uniqueArchiveUnion"])
        self.assertEqual(sum(row["bytes"] for row in data["systemPackages"]), data["systemCounts"]["archiveBytes"])
        native_lock = self.root / "upstream/deeptutor/deeptutor/agents/video_lesson/remotion/package-lock.json"
        self.assertEqual(hashlib.sha256(native_lock.read_bytes()).hexdigest(), data["nodeLockSha256"])
        lock = json.loads(native_lock.read_text(encoding="utf-8"))["packages"]
        self.assertEqual({row["path"] for row in data["nodePackages"]}, set(lock) - {""})
        for row in data["nodePackages"]:
            self.assertEqual(row["integrity"], lock[row["path"]]["integrity"])

    def test_remaining_engine_review_receipts_are_byte_exact(self):
        import json
        folder = self.root / "docs/qa/2026-12-02-native-engine-review"
        data = json.loads((folder / "receipt-manifest.json").read_text(encoding="utf-8"))
        for row in data["files"]:
            with self.subTest(receipt=row["file"]):
                body = (folder / row["file"]).read_bytes()
                self.assertEqual(len(body), row["bytes"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), row["sha256"])

    def test_production_receipt_bytes(self):
        import json
        for name in ("2026-12-01-native-documents", "2026-12-01-native-services", "2026-12-02-native-liteparse", "2026-12-02-native-web", "2026-12-02-native-final-engines", "2026-12-02-contained-animation"):
            folder = self.root / "docs/qa" / name
            data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            for name, digest in data["evidenceHashes"].items():
                with self.subTest(folder=folder.name, receipt=name):
                    self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()

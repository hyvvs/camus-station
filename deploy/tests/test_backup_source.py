"""A bundle alone cannot restore the native shallow roots offline."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("backup_source", Path(__file__).resolve().parents[1] / "backup_source.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SourceBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source with spaces"
        self.source.mkdir()
        self.git(self.source, "init", "-b", "development")
        for key, value in [("user.name", "Synthetic source test"), ("user.email", "source@example.invalid")]:
            self.git(self.source, "config", key, value)
        for text in ["first", "second"]:
            (self.source / "source.txt").write_text(text)
            self.git(self.source, "add", "source.txt")
            self.git(self.source, "commit", "-m", text)
        self.git(self.source, "tag", "native-pin")

    def git(self, root, *args):
        return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL).decode().strip()

    def test_complete_source_and_refs_restore_without_changing_original(self):
        before = self.git(self.source, "show-ref")
        out = self.root / "backup"
        receipt = module.backup_source(self.source, out)
        self.assertTrue(receipt["offlineRestoreVerified"])
        self.assertEqual(receipt["originalShallowBoundaries"], 0)
        self.assertEqual(self.git(out / "source-restore.git", "show-ref"), before)
        self.assertEqual(self.git(self.source, "show-ref"), before)
        self.assertEqual(self.git(out / "source-restore.git", "show", "HEAD:source.txt"), "second")

    def test_shallow_source_restores_with_original_missing_ancestor_boundary(self):
        shallow = self.root / "shallow"
        subprocess.run(["git", "clone", "--depth", "1", self.source.as_uri(), str(shallow)], check=True, capture_output=True)
        receipt = module.backup_source(shallow, self.root / "backup")
        self.assertEqual(receipt["originalShallowBoundaries"], 1)
        self.assertEqual(self.git(self.root / "backup/source-restore.git", "rev-list", "--count", "HEAD"), "1")
        self.assertEqual((self.root / "backup/source-shallow").read_bytes(), (shallow / ".git/shallow").read_bytes())

    def test_detached_head_and_tag_restore(self):
        self.git(self.source, "checkout", "--detach")
        receipt = module.backup_source(self.source, self.root / "backup")
        self.assertIsNone(receipt["headRef"])
        self.assertEqual(self.git(self.root / "backup/source-restore.git", "rev-parse", "HEAD"), receipt["commit"])

    def test_dirty_source_and_existing_or_nested_destinations_are_refused(self):
        existing = self.root / "existing"
        existing.mkdir()
        with self.assertRaises(FileExistsError): module.backup_source(self.source, existing)
        with self.assertRaises(ValueError): module.backup_source(self.source, self.source / "backup")
        (self.source / "untracked.txt").write_text("retain")
        with self.assertRaises(ValueError): module.backup_source(self.source, self.root / "dirty-backup")
        self.assertFalse((self.root / "dirty-backup").exists())


if __name__ == "__main__":
    unittest.main()

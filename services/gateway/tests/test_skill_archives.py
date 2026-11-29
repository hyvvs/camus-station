import io
import stat
import unittest
from unittest.mock import patch
import zipfile

from skill_archives import inspect_zip


def archive(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as writer:
        for name, body in entries:
            writer.writestr(name, body)
    return buffer.getvalue()


class ArchiveTests(unittest.TestCase):
    def test_preview_multiple_packages_and_informational_scripts(self):
        data = archive([
            ("repo/LICENSE", "notice"),
            ("repo/a/SKILL.md", "---\nname: a\n---\nDo something"),
            ("repo/a/scripts/run.mjs", "remote execution candidate, not run"),
            ("repo/b/SKILL.md", "guidance"),
            ("repo/b/assets/a.png", b"image"),
        ])
        result = inspect_zip(data)
        self.assertEqual(result.skill_files, ("repo/a/SKILL.md", "repo/b/SKILL.md"))
        self.assertEqual(result.license_files, ("repo/LICENSE",))
        self.assertEqual(result.executable_candidates, ("repo/a/scripts/run.mjs",))
        self.assertEqual(len(result.sha256), 64)
        self.assertEqual(len(result.files), 5)

    def test_windows_and_unix_path_hazards(self):
        for name in ("../outside", "a/../outside", "/outside", "C:/outside",
                     "x/CON.txt", "x/COM¹", "x/foo:ads",
                     "x/trailing.", "x/trailing ", "x//a"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                inspect_zip(archive([("SKILL.md", "skill"), (name, "bad")]))

    def test_raw_backslash_entry(self):
        # Windows ZipInfo normalizes backslashes while writing. Construct
        # the hostile raw filename in both ZIP headers instead.
        data = archive([("SKILL.md", "skill"), ("x/outside", "bad")])
        data = data.replace(b"x/outside", b"x\\outside")
        with self.assertRaises(ValueError):
            inspect_zip(data)

    def test_path_collision_and_implicit_parent_alias(self):
        for entries in (
            [("a/SKILL.md", "x"), ("A/extra.md", "y")],
            [("a", "file"), ("a/SKILL.md", "x")],
            [("a/SKILL.md", "x"), ("a", "file")],
            [("é/SKILL.md", "x"), ("e\u0301/extra", "y")],
        ):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                inspect_zip(archive(entries))

    def test_explicit_directory_is_valid(self):
        result = inspect_zip(archive([("folder/", b""), ("folder/SKILL.md", "body")]))
        self.assertEqual(result.files, ("folder/SKILL.md",))

    def test_symlink_and_reparse_point_rejected(self):
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        reparse = zipfile.ZipInfo("junction")
        reparse.create_system = 0
        reparse.external_attr = 0x400
        for entry in (link, reparse):
            with self.assertRaises(ValueError):
                inspect_zip(archive([("SKILL.md", "body"), (entry, "target")]))

    def test_limits_and_invalid_content(self):
        for data in (b"bad zip", archive([("README.md", "none")]),
                     archive([("SKILL.md", b"\xff")]), archive([("SKILL.md", " ")])):
            with self.assertRaises(ValueError):
                inspect_zip(data)
        with patch("skill_archives.MAX_EXPANDED_BYTES", 8), self.assertRaises(ValueError):
            inspect_zip(archive([("SKILL.md", "small"), ("other", "large")]))
        with patch("skill_archives.MAX_FILES", 1), self.assertRaises(ValueError):
            inspect_zip(archive([("SKILL.md", "x"), ("other", "y")]))


if __name__ == "__main__":
    unittest.main()

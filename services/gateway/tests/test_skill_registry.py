"""Synthetic fixtures only: no real third-party skill installation or grants."""

import concurrent.futures
from dataclasses import replace
import hashlib
import io
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from skill_archives import inspect_zip
from skill_registry import (
    AlreadyInstalled,
    RegistryConflict,
    RemovalCleanupPending,
    ReviewRejected,
    ReviewedImport,
    SkillNotFound,
    SkillRegistry,
)


SKILL_BYTES = b"\xef\xbb\xbf---\nname: synthetic\ndescription: Keep exact bytes\n---\nRead only\r\n"
ROOT_LICENSE = b"Synthetic MIT license notice for unit test only.\r\n"
ROOT_NOTICE = b"Original upstream author: synthetic test author\n"


def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as stream:
        for name, body in entries:
            stream.writestr(name, body)
    return buffer.getvalue()


def synthetic_zip(body=SKILL_BYTES, *, extras=()):
    return zip_bytes([
        ("project/LICENSE", ROOT_LICENSE),
        ("project/NOTICE", ROOT_NOTICE),
        ("project/study/SKILL.md", body),
        ("project/study/scripts/entry.js", b"console.log('NOT EXECUTED');\n"),
        ("project/study/assets/picture.bin", b"\x00\xff\x81"),
        *extras,
    ])


def approved(data, *, skill_id="synthetic-study", selected="project/study/SKILL.md",
             license_files=("project/LICENSE", "project/NOTICE"),
             license_ids=("MIT",), approved_flag=True):
    return ReviewedImport(
        archive_sha256=inspect_zip(data).sha256,
        selected_skill_file=selected,
        skill_id=skill_id,
        display_name="Synthetic Test Skill",
        license_ids=license_ids,
        reviewed_license_files=license_files,
        reviewed_by="fixture-reviewer",
        decision_ref="TEST-REVIEW-001",
        approved=approved_flag,
    )


class SkillRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.store = SkillRegistry(self.base / "registry")
        self.data = synthetic_zip()
        self.review = approved(self.data)
        self.owner = "learner/alice"
        self.workspace = "algebra"

    def install(self, *, owner=None, data=None, review=None):
        return self.store.install(
            owner or self.owner,
            data if data is not None else self.data,
            review if review is not None else self.review,
        )

    def test_install_detail_list_and_exact_file_bytes(self):
        row = self.install()
        self.assertEqual(row["skillId"], "synthetic-study")
        self.assertEqual(row["revision"], 1)
        self.assertEqual(row["sourceKind"], "local_zip")
        self.assertIsNone(row["gitCommit"])
        self.assertRegex(row["contentSha256"], r"^[a-f0-9]{64}$")
        self.assertEqual(row["versionRef"], f"sha256:{row['contentSha256']}")
        self.assertNotEqual(row["contentSha256"], row["archiveSha256"])
        self.assertEqual(row["archiveSha256"], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(row["files"], ["SKILL.md", "assets/picture.bin", "scripts/entry.js"])
        self.assertEqual(row["executableCandidates"], ["scripts/entry.js"])
        self.assertEqual(row["inheritedNotices"], ["project/LICENSE", "project/NOTICE"])
        self.assertEqual(row["reviewedLicenseFiles"], ["project/LICENSE", "project/NOTICE"])
        self.assertEqual(row["licenseIds"], ["MIT"])
        self.assertEqual(self.store.detail(self.owner, "SYNTHETIC-STUDY"), row)
        self.assertEqual([item["skillId"] for item in self.store.list(self.owner)], [row["skillId"]])
        self.assertEqual(self.store.read(self.owner, "synthetic-study"), SKILL_BYTES)
        self.assertEqual(self.store.read(self.owner, "synthetic-study", "assets/picture.bin"), b"\x00\xff\x81")
        self.assertEqual(self.store.read(self.owner, "synthetic-study", "project/LICENSE", inherited_notice=True),
                         ROOT_LICENSE)
        self.assertEqual(self.store.read(self.owner, "synthetic-study", "project/NOTICE", inherited_notice=True),
                         ROOT_NOTICE)
        self.assertEqual(self.store.enabled_catalog(self.owner, self.workspace), [])
        self.assertFalse(row.get("enabled", False))

    def test_selects_only_one_package_preserving_ancestor_and_nested_notices(self):
        data = synthetic_zip(extras=[
            ("LICENSE", b"Archive root notice\n"),
            ("project/THIRD_PARTY_NOTICES.md", b"Third-party notices\n"),
            ("project/CREDITS.md", b"Reviewed optional author credit\n"),
            ("project/study/vendor/LICENSE.tpl", b"Custom bundled notice\r\n"),
            ("project/sibling/SKILL.md", b"separate skill\n"),
            ("project/sibling/scripts/evil.sh", b"not copied or executed\n"),
            ("project/sibling/LICENSE", b"unrelated license\n"),
            ("project/unrelated.md", b"unrelated\n"),
        ])
        review = approved(
            data,
            license_files=(
                "LICENSE", "project/LICENSE", "project/NOTICE",
                "project/THIRD_PARTY_NOTICES.md", "project/CREDITS.md",
                "project/study/vendor/LICENSE.tpl",
            ),
        )
        row = self.install(data=data, review=review)
        self.assertIn("vendor/LICENSE.tpl", row["files"])
        self.assertEqual(row["inheritedNotices"], [
            "LICENSE", "project/CREDITS.md", "project/LICENSE",
            "project/NOTICE", "project/THIRD_PARTY_NOTICES.md",
        ])
        self.assertEqual(row["executableCandidates"], ["scripts/entry.js"])
        self.assertEqual(
            self.store.read(self.owner, "synthetic-study", "vendor/LICENSE.tpl"),
            b"Custom bundled notice\r\n",
        )
        self.assertEqual(
            self.store.read(self.owner, "synthetic-study", "project/THIRD_PARTY_NOTICES.md",
                            inherited_notice=True),
            b"Third-party notices\n",
        )
        self.assertEqual(
            self.store.read(self.owner, "synthetic-study", "project/CREDITS.md",
                            inherited_notice=True),
            b"Reviewed optional author credit\n",
        )
        with self.assertRaises(FileNotFoundError):
            self.store.read(self.owner, "synthetic-study", "sibling/SKILL.md")
        with self.assertRaises(FileNotFoundError):
            self.store.read(self.owner, "synthetic-study", "unrelated.md")
        with self.assertRaises(FileNotFoundError):
            self.store.read(self.owner, "synthetic-study", "project/sibling/LICENSE", inherited_notice=True)

    def test_owner_private_installs_can_have_same_casefolded_name(self):
        first = self.install()
        other_data = synthetic_zip(body=b"Different owner's original bytes\n")
        second = self.store.install("learner/bob", other_data, approved(other_data, skill_id="SYNTHETIC-STUDY"))
        self.assertNotEqual(first["versionRef"], second["versionRef"])
        self.assertEqual(second["skillId"], first["skillId"])
        self.assertEqual(self.store.read("learner/bob", "synthetic-study"), b"Different owner's original bytes\n")
        self.assertEqual(self.store.read(self.owner, "synthetic-study"), SKILL_BYTES)
        self.assertEqual(len(self.store.list(self.owner)), 1)
        self.assertEqual(len(self.store.list("learner/bob")), 1)
        self.assertEqual(self.store.list("learner/charlie"), [])
        with self.assertRaises(SkillNotFound):
            self.store.read("learner/charlie", "synthetic-study")
        with self.assertRaises(SkillNotFound):
            self.store.detail("learner/charlie", "synthetic-study")
        with self.assertRaises(SkillNotFound):
            self.store.update("learner/charlie", "synthetic-study", self.data, self.review, expected_revision=1)
        with self.assertRaises(SkillNotFound):
            self.store.remove("learner/charlie", "synthetic-study", expected_revision=1)
        self.assertEqual(self.store.detail(self.owner, "synthetic-study"), first)

    def test_install_rejects_same_owner_name_collision_in_any_case(self):
        self.install()
        changed = synthetic_zip(body=b"new contents")
        with self.assertRaises(AlreadyInstalled):
            self.store.install(self.owner, changed, approved(changed, skill_id="SYNTHETIC-STUDY"))
        self.assertEqual(self.store.read(self.owner, "synthetic-study"), SKILL_BYTES)

    def test_enabling_is_scoped_to_owner_workspace_and_content_version(self):
        original = self.install()
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, original["skillId"]))
        self.assertEqual(self.store.detail(self.owner, original["skillId"], workspace=self.workspace)["enablementRevision"], 0)
        state = self.store.set_enabled(
            self.owner, self.workspace, "SYNTHETIC-STUDY", True, expected_revision=0
        )
        self.assertEqual(state["revision"], 1)
        self.assertEqual(state["versionRef"], original["versionRef"])
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        for owner, workspace in (
            (self.owner, "geometry"),
            ("learner/bob", self.workspace),
            ("Learner/alice", self.workspace),
        ):
            self.assertFalse(self.store.is_enabled(owner, workspace, "synthetic-study"))
        catalog = self.store.enabled_catalog(self.owner, self.workspace)
        self.assertEqual(catalog, [{
            "skillId": "synthetic-study",
            "versionRef": original["versionRef"],
            "sourceKind": "local_zip",
            "contentSha256": original["contentSha256"],
            "gitCommit": None,
        }])
        self.assertEqual(self.store.enabled_catalog(self.owner, "geometry"), [])
        reloaded = SkillRegistry(self.base / "registry")
        self.assertTrue(reloaded.is_enabled(self.owner, self.workspace, "SYNTHETIC-STUDY"))
        self.assertTrue(reloaded.list(self.owner, workspace=self.workspace)[0]["enabled"])
        self.assertEqual(reloaded.list(self.owner, workspace=self.workspace)[0]["enablementRevision"], 1)
        with self.assertRaises(RegistryConflict):
            self.store.set_enabled(self.owner, self.workspace, "synthetic-study", False, expected_revision=0)
        disabled = self.store.set_enabled(
            self.owner, self.workspace, "synthetic-study", False, expected_revision=1
        )
        self.assertEqual(disabled["revision"], 2)
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))

    def test_update_revision_preserves_old_exact_version_and_requires_reenable(self):
        old = self.install()
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        updated_zip = synthetic_zip(body=b"Upgraded bytes\r\n")
        updated_review = approved(updated_zip)
        with self.assertRaises(RegistryConflict):
            self.store.update(self.owner, "synthetic-study", updated_zip, updated_review, expected_revision=4)
        new = self.store.update(
            self.owner, "synthetic-study", updated_zip, updated_review, expected_revision=1
        )
        self.assertEqual(new["revision"], 2)
        self.assertEqual(new["versions"], [old["versionRef"], new["versionRef"]])
        self.assertNotEqual(old["versionRef"], new["versionRef"])
        self.assertEqual(self.store.read(self.owner, "synthetic-study"), b"Upgraded bytes\r\n")
        self.assertEqual(self.store.read(self.owner, "synthetic-study", version_ref=old["versionRef"]), SKILL_BYTES)
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(self.store.enabled_catalog(self.owner, self.workspace), [])
        again = self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=1)
        self.assertEqual(again["versionRef"], new["versionRef"])
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        with self.assertRaises(AlreadyInstalled):
            self.store.update(self.owner, "synthetic-study", updated_zip, updated_review, expected_revision=2)

    def test_remove_deletes_package_versions_and_scopes_but_preserves_outputs(self):
        original = self.install()
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        self.store.set_enabled(self.owner, "geometry", "synthetic-study", True, expected_revision=0)
        output = self.base / "workspaces" / "algebra" / "outputs" / "essay.md"
        output.parent.mkdir(parents=True)
        output.write_bytes(b"Skill-created output stays independent")
        scope_path = self.store._scope_file(self.owner, self.workspace, "synthetic-study")
        version_path = self.store._version_dir(self.owner, "synthetic-study", original["contentSha256"])
        self.assertTrue(scope_path.exists())
        self.assertTrue(version_path.exists())
        with self.assertRaises(RegistryConflict):
            self.store.remove(self.owner, "synthetic-study", expected_revision=0)
        result = self.store.remove(self.owner, "SYNTHETIC-STUDY", expected_revision=1)
        self.assertTrue(result["removed"])
        self.assertEqual(result["versionsRemoved"], 1)
        self.assertEqual(self.store.list(self.owner), [])
        with self.assertRaises(SkillNotFound):
            self.store.read(self.owner, "synthetic-study")
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(output.read_bytes(), b"Skill-created output stays independent")
        self.assertFalse(self.store._skill_root(self.owner, "synthetic-study").exists())
        self.assertFalse(version_path.exists())
        self.assertFalse(scope_path.exists())
        self.assertFalse(self.store._scope_file(self.owner, "geometry", "synthetic-study").exists())
        self.assertEqual(self.store.cleanup_removed(self.owner), 0)

        # New installation starts with no retained versions or scope grants.
        reinstalled = self.install()
        self.assertNotEqual(reinstalled["installationId"], original["installationId"])
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(
            self.store.detail(self.owner, "synthetic-study", workspace=self.workspace)["enablementRevision"], 0
        )
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))

    def test_removing_one_owner_does_not_touch_another_owner_or_outputs(self):
        self.install()
        bob_data = synthetic_zip(body=b"Bob's distinct skill")
        self.store.install("learner/bob", bob_data, approved(bob_data, skill_id="Synthetic-Study"))
        self.store.set_enabled("learner/bob", "algebra", "synthetic-study", True, expected_revision=0)
        independent_output = self.base / "external-workspaces" / "bob" / "outputs" / "essay.md"
        independent_output.parent.mkdir(parents=True)
        independent_output.write_bytes(b"Bob keeps this document")
        self.store.remove(self.owner, "synthetic-study", expected_revision=1)
        self.assertEqual(self.store.list(self.owner), [])
        self.assertTrue(self.store.is_enabled("learner/bob", "algebra", "synthetic-study"))
        self.assertEqual(self.store.read("learner/bob", "synthetic-study"), b"Bob's distinct skill")
        self.assertEqual(independent_output.read_bytes(), b"Bob keeps this document")

    def test_remove_precommit_rename_failure_preserves_package_and_enablement(self):
        original = self.install()
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        with patch("skill_registry.os.rename", side_effect=OSError("rename failed")):
            with self.assertRaisesRegex(OSError, "rename failed"):
                self.store.remove(self.owner, "synthetic-study", expected_revision=1)
        self.assertEqual(self.store.detail(self.owner, "synthetic-study")["versionRef"], original["versionRef"])
        self.assertEqual(self.store.read(self.owner, "synthetic-study"), SKILL_BYTES)
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(self.store.cleanup_removed(self.owner), 0)

    def test_remove_postcommit_cleanup_failure_is_explicit_and_retryable(self):
        self.install()
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        with patch("skill_registry.shutil.rmtree", side_effect=OSError("locked file")):
            with self.assertRaises(RemovalCleanupPending):
                self.store.remove(self.owner, "synthetic-study", expected_revision=1)
        self.assertEqual(self.store.list(self.owner), [])
        self.assertFalse(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertFalse(self.store._skill_root(self.owner, "synthetic-study").exists())
        self.assertEqual(self.store.cleanup_removed(self.owner), 1)
        self.assertEqual(self.store.cleanup_removed(self.owner), 0)

    def test_wrong_archive_or_license_review_does_not_write_any_version(self):
        tests = [
            replace(self.review, approved=False),
            replace(self.review, archive_sha256="0" * 64),
            replace(self.review, license_ids=("NOASSERTION",)),
            replace(self.review, license_ids=("AGPL-3.0-or-later",)),
            replace(self.review, license_ids=("LGPL-3.0-or-later",)),
            replace(self.review, license_ids=("GPL-3.0",)),
            replace(self.review, license_ids=(["MIT"],)),
            replace(self.review, reviewed_license_files=("project/LICENSE",)),
            replace(self.review, reviewed_license_files=(["project/LICENSE"],)),
            replace(self.review, reviewed_by=""),
            replace(self.review, decision_ref=""),
            replace(self.review, selected_skill_file="project/other/SKILL.md"),
            replace(self.review, selected_skill_file=None),
            replace(self.review, skill_id="book-study"),
        ]
        for review in tests:
            with self.subTest(review=review), self.assertRaises(ReviewRejected):
                self.store.install(self.owner, self.data, review)
        with self.assertRaises(ReviewRejected):
            self.store.install(self.owner, self.data, None)
        with self.assertRaises(ReviewRejected):
            self.store.install(self.owner, self.data, {"license": "MIT"})
        self.assertEqual(self.store.list(self.owner), [])
        self.assertFalse((self.base / "registry" / "owners").exists())

    def test_missing_license_or_nested_skill_is_rejected(self):
        no_license = zip_bytes([("SKILL.md", b"Original standalone text")])
        review = approved(no_license, selected="SKILL.md", license_files=())
        with self.assertRaises(ReviewRejected):
            self.store.install(self.owner, no_license, review)
        nested = synthetic_zip(extras=[("project/study/extra/SKILL.md", b"Other package")])
        with self.assertRaises(ReviewRejected):
            self.store.install(self.owner, nested, approved(nested))
        gated_path = zip_bytes([
            ("repo/LICENSE", ROOT_LICENSE),
            ("repo/book-study/SKILL.md", b"synthetic only"),
        ])
        with self.assertRaises(ReviewRejected):
            self.store.install(
                self.owner, gated_path,
                approved(gated_path, selected="repo/book-study/SKILL.md",
                         skill_id="renamed-package", license_files=("repo/LICENSE",)),
            )
        self.assertEqual(self.store.list(self.owner), [])

    def test_zip_traversal_alias_symlink_and_duplicate_entry_are_rejected(self):
        for entries in [
            [("../outside", b"bad")],
            [("project/study/../outside", b"bad")],
            [("project/study/CON.txt", b"bad")],
            [("PROJECT/STUDY/scripts/evil.js", b"case alias")],
            [("project/study/SKILL.md", b"duplicate")],
        ]:
            data = synthetic_zip(extras=entries)
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.store.install(self.owner, data, self.review)
        symlink = zipfile.ZipInfo("project/study/symlink")
        symlink.create_system = 3
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        data = synthetic_zip(extras=[(symlink, "../outside")])
        with self.assertRaises(ValueError):
            self.store.install(self.owner, data, self.review)
        self.assertEqual(self.store.list(self.owner), [])

    def test_read_rejects_traversal_and_unlisted_content(self):
        row = self.install()
        for name in ("../../outside", "/etc/passwd", "scripts/../SKILL.md",
                     "metadata.json", "unknown", "..\\registry.json"):
            with self.subTest(name=name), self.assertRaises(FileNotFoundError):
                self.store.read(self.owner, "synthetic-study", name)
        with self.assertRaises(SkillNotFound):
            self.store.read(self.owner, "synthetic-study", version_ref="sha256:" + "0" * 64)
        with self.assertRaises(ValueError):
            self.store.read(self.owner, "synthetic-study", inherited_notice="yes")
        self.assertEqual(row["sourceKind"], "local_zip")
        self.assertIsNone(row["gitCommit"])
        with self.assertRaises(TypeError):
            ReviewedImport(**{**self.review.__dict__, "git_commit": "a" * 40})

    def test_immutable_file_tampering_is_detected(self):
        row = self.install()
        version = self.store._version_dir(self.owner, "synthetic-study", row["contentSha256"])
        (version / "payload" / "SKILL.md").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "modified"):
            self.store.read(self.owner, "synthetic-study")
        with self.assertRaises(ValueError):
            self.store._publish_version(
                self.owner, "synthetic-study", {"SKILL.md": SKILL_BYTES}, {}, {
                    "contentSha256": row["contentSha256"], "versionRef": row["versionRef"],
                },
            )

    def test_atomic_install_failure_leaves_no_registered_skill_or_version(self):
        with patch.object(self.store, "_atomic_json", side_effect=OSError("cannot commit pointer")):
            with self.assertRaisesRegex(OSError, "cannot commit"):
                self.install()
        self.assertEqual(self.store.list(self.owner), [])
        self.assertEqual(list((self.base / "registry").rglob("sha256-*")), [])
        self.assertEqual(list((self.base / "registry").rglob(".pending-*")), [])
        self.assertEqual(list((self.base / "registry").rglob(".registry-*")), [])

    def test_atomic_staging_write_failure_cleans_pending_version(self):
        with patch("skill_registry._write_bytes", side_effect=OSError("disk write failed")):
            with self.assertRaisesRegex(OSError, "disk write failed"):
                self.install()
        self.assertEqual(self.store.list(self.owner), [])
        self.assertEqual(list((self.base / "registry").rglob(".pending-*")), [])
        self.assertEqual(list((self.base / "registry").rglob("sha256-*")), [])

    def test_atomic_update_failure_keeps_old_version_and_enablement(self):
        old = self.install()
        self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        data = synthetic_zip(body=b"second version")
        with patch.object(self.store, "_atomic_json", side_effect=OSError("commit failed")):
            with self.assertRaises(OSError):
                self.store.update(self.owner, "synthetic-study", data, approved(data), expected_revision=1)
        current = self.store.detail(self.owner, "synthetic-study")
        self.assertEqual(current["versionRef"], old["versionRef"])
        self.assertEqual(current["revision"], 1)
        self.assertEqual(current["versions"], [old["versionRef"]])
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(list((self.base / "registry").rglob("sha256-*")), [
            self.store._version_dir(self.owner, "synthetic-study", old["contentSha256"]),
        ])

    def test_atomic_scope_enablement_failure_preserves_old_decision(self):
        self.install()
        state = self.store.set_enabled(self.owner, self.workspace, "synthetic-study", True, expected_revision=0)
        with patch.object(self.store, "_atomic_json", side_effect=OSError("scope failed")):
            with self.assertRaises(OSError):
                self.store.set_enabled(self.owner, self.workspace, "synthetic-study", False, expected_revision=1)
        self.assertTrue(self.store.is_enabled(self.owner, self.workspace, "synthetic-study"))
        self.assertEqual(
            self.store.detail(self.owner, "synthetic-study", workspace=self.workspace)["enablementRevision"],
            state["revision"],
        )

    def test_concurrent_install_same_owner_allows_only_one(self):
        def attempt():
            try:
                self.install()
                return "installed"
            except AlreadyInstalled:
                return "conflict"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcome = list(pool.map(lambda _: attempt(), range(2)))
        self.assertCountEqual(outcome, ["installed", "conflict"])
        self.assertEqual(len(self.store.list(self.owner)), 1)

    def test_owner_storage_redirect_is_rejected_if_symlinks_available(self):
        owner_root = self.store._owner_root(self.owner)
        owner_root.parent.mkdir(parents=True, exist_ok=True)
        outside = self.base / "other-owner-data"
        outside.mkdir()
        try:
            os.symlink(outside, owner_root, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("creating Windows symlinks requires privileges")
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(list(outside.rglob("*")), [])

    def test_tombstone_cleanup_rejects_unexpected_names_and_preserves_them(self):
        tombstones = self.store._owner_root(self.owner) / ".removed"
        wrong = tombstones / "unrelated-content"
        wrong.mkdir(parents=True)
        keep = wrong / "user-data.txt"
        keep.write_bytes(b"never delete an unexpected directory")
        with self.assertRaises(ValueError):
            self.store.cleanup_removed(self.owner)
        self.assertEqual(keep.read_bytes(), b"never delete an unexpected directory")


if __name__ == "__main__":
    unittest.main()

import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from skill_chats import ChatNotFound, RevisionConflict, SkillChats


class SkillChatsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = SkillChats(self.root)
        self.owner = "learner/one"
        self.workspace = "math"
        self.pin = "git:" + "a" * 40
        self.chat = self.store.create(
            self.owner, self.workspace, skill_id="socratic-tutor",
            version_ref=self.pin, model_id="local-model"
        )
        self.id = self.chat["chatId"]

    def change(self, action, **kwargs):
        self.chat = self.store.change(
            self.owner, self.workspace, self.id, revision=self.chat["revision"],
            action=action, **kwargs
        )
        return self.chat

    def active(self):
        return self.store.active_for_turn(self.owner, self.workspace, self.id)

    def test_restart_and_model_change_preserve_pinned_skill(self):
        self.change("model", model_id="other-model")
        self.store = SkillChats(self.root)
        self.assertEqual(self.store.get(self.owner, self.workspace, self.id)["modelId"], "other-model")
        self.assertEqual(self.active(), [
            {"skillId": "socratic-tutor", "versionRef": self.pin, "status": "active"}
        ])

    def test_pause_resume_end_persist(self):
        self.change("pause", skill_id="socratic-tutor")
        self.store = SkillChats(self.root)
        self.assertEqual(self.active(), [])
        self.assertEqual(self.store.get(self.owner, self.workspace, self.id)["bindings"][0]["status"], "paused")
        self.change("resume", skill_id="socratic-tutor")
        self.assertEqual(len(self.active()), 1)
        self.change("end", skill_id="socratic-tutor")
        self.assertEqual(SkillChats(self.root).get(self.owner, self.workspace, self.id)["bindings"], [])

    def test_three_ordered_skills_and_primary(self):
        self.change("attach", skill_id="html", version_ref="git:" + "b" * 40)
        self.change("attach", skill_id="book-study", version_ref="sha256:" + "c" * 64)
        with self.assertRaises(ValueError):
            self.change("attach", skill_id="fourth", version_ref=self.pin)
        with self.assertRaises(ValueError):
            self.change("reorder", order=["html", "html", "book-study"])
        self.change("reorder", order=["html", "book-study", "socratic-tutor"])
        self.assertEqual([b["skillId"] for b in self.active()], ["html", "book-study", "socratic-tutor"])
        self.change("pause", skill_id="html")
        self.assertEqual(self.active()[0]["skillId"], "book-study")

    def test_duplicate_cannot_silently_update_pin(self):
        with self.assertRaises(ValueError):
            self.change("attach", skill_id="socratic-tutor", version_ref="git:" + "b" * 40)
        self.assertEqual(self.active()[0]["versionRef"], self.pin)

    def test_owner_and_workspace_isolation(self):
        for owner, workspace in [("other", self.workspace), (self.owner, "other"), ("Learner/one", self.workspace)]:
            with self.assertRaises(ChatNotFound):
                self.store.get(owner, workspace, self.id)
            self.assertEqual(self.store.list(owner, workspace), [])
        self.assertEqual([c["chatId"] for c in self.store.list(self.owner, self.workspace)], [self.id])

    def test_untrusted_identifiers_are_not_paths(self):
        chat = self.store.create("../outside", "C:\\unsafe")
        self.assertEqual(self.store.get("../outside", "C:\\unsafe", chat["chatId"]), chat)
        self.assertTrue(all(self.root in f.parents for f in self.root.rglob("*.json")))
        with self.assertRaises(ValueError):
            self.store.get(self.owner, self.workspace, "../../outside")

    def test_invalid_pin_and_missing_pair(self):
        for pin in ("main", "git:" + "A" * 40, "git:" + "a" * 39, "a" * 40, "sha256:" + "b" * 40):
            with self.assertRaises(ValueError):
                self.change("attach", skill_id="new", version_ref=pin)
        with self.assertRaises(ValueError):
            self.store.create(self.owner, self.workspace, skill_id="new")

    def test_stale_revision_and_concurrent_updates(self):
        def edit(model):
            try:
                return self.store.change(
                    self.owner, self.workspace, self.id, revision=1,
                    action="model", model_id=model
                )["modelId"]
            except RevisionConflict:
                return "conflict"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(edit, ("a", "b")))
        self.assertEqual(result.count("conflict"), 1)
        self.assertEqual(self.store.get(self.owner, self.workspace, self.id)["revision"], 2)

    def test_invalid_edit_does_not_change_disk(self):
        with self.assertRaises(ValueError):
            self.change("unrecognized")
        self.assertEqual(self.store.get(self.owner, self.workspace, self.id), self.chat)


if __name__ == "__main__":
    unittest.main()

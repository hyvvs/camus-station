import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from skill_archives import inspect_zip
from skill_chats import SkillChats
from skill_permissions import ReviewedSkill, SkillPermissions
from skill_preferences import SkillPreferences
from skill_registry import SkillRegistry, ReviewedImport
from skill_turns import SkillTurns, ReviewedManifest, SelectionError


def fixture(body="Original synthetic tutoring guidance."):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as stream:
        stream.writestr("SKILL.md", body)
        stream.writestr("LICENSE", "Synthetic test fixture notice")
    return buffer.getvalue()


class TurnSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.registry = SkillRegistry(self.root / "registry")
        self.chats = SkillChats(self.root / "chats")
        self.policy = SkillPermissions(self.root / "policy")
        self.prefs = SkillPreferences(self.root / "prefs")
        self.owner, self.workspace = "owner", "workspace"
        self.manifests = {}
        self.turns = SkillTurns(self.registry, self.chats, self.policy, self.prefs,
                                lambda owner, skill, version: self.manifests.get((owner, skill, version)))
        self.sample = self.install("sample", {"network"})

    def install(self, skill_id, capabilities):
        data = fixture()
        review = ReviewedImport(
            archive_sha256=inspect_zip(data).sha256, selected_skill_file="SKILL.md",
            skill_id=skill_id, display_name="Synthetic", license_ids=("MIT",),
            reviewed_license_files=("LICENSE",), reviewed_by="fixture",
            decision_ref="TEST-REVIEW", approved=True,
        )
        row = self.registry.install(self.owner, data, review)
        self.registry.set_enabled(self.owner, self.workspace, skill_id, True, expected_revision=0)
        authorization = ReviewedSkill(skill_id, row["versionRef"], frozenset(capabilities))
        manifest = {
            "id": skill_id, "description": "Study fractions mathematics",
            "commands": [{"name": "start", "positionals": [{"name": "topic"}],
                          "flags": {"chapter": {"type": "integer"}}}],
            "default_command": "start",
        }
        self.manifests[(self.owner, skill_id, row["versionRef"])] = ReviewedManifest(manifest, authorization)
        return authorization

    def create(self, skill_id=None):
        return self.turns.create_chat(self.owner, self.workspace, skill_id=skill_id)["chatId"]

    def prepare(self, chat_id, text):
        return self.turns.prepare_turn(self.owner, self.workspace, chat_id, text)

    def test_suggestion_does_not_load_body(self):
        chat = self.create()
        with patch.object(self.registry, "read", side_effect=AssertionError("must not load")):
            plan = self.prepare(chat, "Teach me fractions")
        self.assertEqual(plan["suggestion"]["skill_id"], "sample")
        self.assertEqual(plan["skills"], [])

    def test_typed_command_validates_and_asks_once(self):
        chat = self.create()
        text = '/sample "Fractions and ratios" --chapter 3'
        plan = self.prepare(chat, text)
        self.assertEqual(plan["invocation"]["arguments"], {"topic": "Fractions and ratios"})
        self.assertEqual(plan["invocation"]["flags"], {"chapter": 3})
        self.assertEqual(plan["skills"][0]["status"], "ask")
        self.assertNotIn("guidance", plan["skills"][0])
        self.policy.decide(self.owner, self.workspace, chat, self.sample, "allow")
        plan = self.prepare(chat, text)
        self.assertEqual(plan["skills"][0]["status"], "approved")
        self.assertEqual(plan["skills"][0]["guidance"], "Original synthetic tutoring guidance.")
        self.assertEqual(self.chats.active_for_turn(self.owner, self.workspace, chat), [])

    def test_attached_turns_reapply_after_restart_and_model_change(self):
        chat = self.create("sample")
        self.policy.decide(self.owner, self.workspace, chat, self.sample, "allow")
        self.chats.change(self.owner, self.workspace, chat, revision=1, action="model", model_id="other")
        self.turns = SkillTurns(
            SkillRegistry(self.root / "registry"), SkillChats(self.root / "chats"),
            SkillPermissions(self.root / "policy"), SkillPreferences(self.root / "prefs"),
            lambda owner, skill, version: self.manifests.get((owner, skill, version)),
        )
        plan = self.prepare(chat, "What is next?")
        self.assertEqual(plan["skills"][0]["origin"], "attached")
        self.assertEqual(plan["skills"][0]["status"], "approved")

    def test_disabled_pin_never_reapplies_even_with_permission(self):
        chat = self.create("sample")
        self.policy.decide(self.owner, self.workspace, chat, self.sample, "always-allow")
        self.registry.set_enabled(self.owner, self.workspace, "sample", False, expected_revision=1)
        plan = self.prepare(chat, "Continue")
        self.assertEqual(plan["skills"][0]["status"], "inactive")
        self.assertNotIn("guidance", plan["skills"][0])
        with self.assertRaises(SelectionError):
            self.create("sample")

    def test_cross_owner_cannot_resolve_installed_skill(self):
        with self.assertRaises(SelectionError):
            self.turns.create_chat("other", self.workspace, skill_id="sample")
        other = self.turns.create_chat("other", self.workspace)["chatId"]
        plan = self.turns.prepare_turn("other", self.workspace, other, "use sample")
        self.assertIsNone(plan["invocation"])
        self.assertEqual(plan["skills"], [])

    def test_dismissal_disables_implicit_not_explicit(self):
        chat = self.create()
        self.prefs.dismiss(self.owner, self.workspace, 0, "sample", True)
        self.assertIsNone(self.prepare(chat, "teach fractions")["suggestion"])
        self.assertEqual(self.prepare(chat, "use sample")["skills"][0]["status"], "ask")


if __name__ == "__main__":
    unittest.main()

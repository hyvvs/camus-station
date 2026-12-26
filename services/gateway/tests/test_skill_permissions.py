import tempfile
import unittest
from pathlib import Path

from skill_permissions import ReviewedSkill, SkillPermissions


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.policy = SkillPermissions(self.root)
        self.skill = ReviewedSkill("sample", "git:" + "a" * 40, frozenset({"exec", "network"}))

    def evaluate(self, chat="chat", skill=None, owner="owner", workspace="workspace"):
        return self.policy.evaluate(owner, workspace, chat, skill or self.skill)

    def choose(self, choice, chat="chat"):
        self.policy.decide("owner", "workspace", chat, self.skill, choice)

    def test_worker_pause_is_a_scoped_veto_and_invalidates_resumed_work(self):
        for op in ("network", "workspace-write", "workspace-read", "exec", "mcp"):
            target = ReviewedSkill("test", self.skill.version, frozenset({op}))
            self.policy.set_trust_all("owner", "workspace", True)
            def check(scheduled=True, skill=target):
                return self.policy.agent_decision("owner", "workspace", "chat", skill,
                                                  ["agent", "child"], scheduled=scheduled)
            before, pin, scoped, _ = check()
            self.assertEqual(before.status, "approved")
            self.policy.set_worker_pause("owner", "workspace", op, True)
            self.policy = SkillPermissions(self.root)
            self.assertEqual(self.policy.paused_operations("owner", "workspace"), [op])
            self.assertFalse(self.policy.paused_operations("other", "workspace"))
            self.assertFalse(self.policy.paused_operations("owner", "other"))
            for scheduled in (True, False):
                self.assertEqual(check(scheduled)[0].status, "denied")
            self.assertEqual(check(skill=ReviewedSkill("other", target.version, frozenset()))[0].status, "approved")
            self.policy.set_worker_pause("owner", "workspace", op, False)
            resumed, fresh, restored, _ = check()
            self.assertEqual(resumed, before)
            self.assertEqual(scoped, restored)
            self.assertNotEqual(pin, fresh)
            self.assertFalse(self.policy.paused_operations("owner", "workspace"))
        self.policy.set_trust_all("owner", "workspace", False)
        self.assertEqual(check()[0].status, "ask")

    def test_once_per_chat_survives_restart(self):
        self.assertEqual(self.evaluate().status, "ask")
        self.choose("allow")
        self.policy = SkillPermissions(self.root)
        for _ in range(5):
            result = self.evaluate()
            self.assertEqual(result.status, "approved")
            self.assertEqual(result.capabilities, {"exec", "network"})
        self.assertEqual(self.evaluate("other-chat").status, "ask")

    def test_always_approval_workspace_scope(self):
        self.choose("always-allow")
        self.assertEqual(self.evaluate("other-chat").status, "approved")
        self.assertEqual(self.evaluate(owner="other").status, "ask")
        self.assertEqual(self.evaluate(workspace="other").status, "ask")

    def test_not_now_is_remembered_and_overrides_trust(self):
        self.policy.set_trust_all("owner", "workspace", True)
        self.choose("not-now")
        self.assertEqual(self.evaluate().status, "denied")
        self.assertEqual(self.evaluate("other-chat").status, "approved")
        self.choose("allow")
        self.assertEqual(self.evaluate().status, "approved")

    def test_version_and_envelope_changes_do_not_inherit_explicit_grant(self):
        self.choose("always-allow")
        changed = ReviewedSkill("sample", "git:" + "b" * 40, self.skill.capabilities)
        expanded = ReviewedSkill("sample", "git:" + "a" * 40, self.skill.capabilities | {"mcp"})
        self.assertEqual(self.evaluate(skill=changed).status, "ask")
        self.assertEqual(self.evaluate(skill=expanded).status, "ask")

    def test_trusted_source_and_starter_pack(self):
        self.policy.set_trusted_source("owner", "workspace", "github.com/o/r", True)
        trusted = ReviewedSkill("sample", "git:" + "a" * 40, self.skill.capabilities, "github.com/o/r")
        self.assertEqual(self.evaluate(skill=trusted).status, "approved")
        self.assertEqual(self.evaluate().status, "ask")
        self.policy.set_trusted_source("owner", "workspace", "github.com/o/r", False)
        self.assertEqual(self.evaluate(skill=trusted).status, "ask")
        starter = ReviewedSkill("starter", "git:" + "b" * 40, self.skill.capabilities, starter_pack=True)
        self.assertEqual(self.evaluate(skill=starter).status, "approved")

    def test_revocation_overrides_trust_and_explicit_grant(self):
        self.choose("always-allow")
        self.policy.set_trust_all("owner", "workspace", True)
        self.policy.revoke("owner", "workspace", self.skill)
        self.assertEqual(self.evaluate().status, "denied")
        self.choose("always-allow")
        self.assertEqual(self.evaluate().status, "approved")

    def test_trust_all_does_not_add_capabilities_or_allow_host(self):
        self.policy.set_trust_all("owner", "workspace", True)
        limited = ReviewedSkill("sample", "git:" + "a" * 40, frozenset({"network"}))
        self.assertEqual(self.evaluate(skill=limited).capabilities, {"network"})
        for capability in ("host-exec", "provider-keys", "app-data", "other-owner-data"):
            with self.assertRaises(ValueError):
                ReviewedSkill("hostile", "git:" + "a" * 40, frozenset({capability}))

    def test_prompt_only_needs_no_permission(self):
        prompt = ReviewedSkill("prompt", "sha256:" + "b" * 64, frozenset())
        self.assertEqual(self.evaluate(skill=prompt).status, "approved")
        self.assertEqual(self.evaluate(skill=prompt).capabilities, frozenset())


if __name__ == "__main__":
    unittest.main()

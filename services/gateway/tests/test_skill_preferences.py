import tempfile
import unittest
from pathlib import Path

from skill_preferences import PreferencesConflict, SkillPreferences


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = SkillPreferences(self.root)
        self.owner = "owner"
        self.workspace = "workspace"
        self.ref = {"skill_id": "sample", "version_ref": "git:" + "a" * 40}
        self.schema = {
            "theme": {"type": "string", "choices": ["paper", "blueprint"]},
            "open": {"type": "boolean"},
            "secret": {"type": "string", "secret": True},
        }

    def state(self):
        return self.store.get(self.owner, self.workspace)

    def mutate(self, method, **values):
        return getattr(self.store, method)(self.owner, self.workspace, self.state()["revision"], **values)

    def test_default_off_and_persistent_rule_toggle(self):
        self.assertFalse(self.state()["autoActivate"])
        self.assertEqual(self.store.active_rules(self.owner, self.workspace), [])
        self.mutate("set_rule", **self.ref, rule_id="always", enabled=True)
        self.store = SkillPreferences(self.root)
        self.assertEqual(len(self.store.active_rules(self.owner, self.workspace)), 1)
        self.mutate("set_rule", **self.ref, rule_id="always", enabled=False)
        self.assertEqual(self.store.active_rules(self.owner, self.workspace), [])

    def test_subject_rule_deduplication(self):
        self.mutate("set_rule", **self.ref, rule_id="always", enabled=True)
        self.mutate("set_rule", **self.ref, rule_id="always", enabled=True, subject="math")
        self.mutate("set_rule", **self.ref, rule_id="reading", enabled=True, subject="history")
        self.assertEqual(len(self.store.active_rules(self.owner, self.workspace, "math")), 1)
        self.assertEqual(len(self.store.active_rules(self.owner, self.workspace, "history")), 2)
        self.assertEqual(len(self.store.active_rules(self.owner, self.workspace, "science")), 1)

    def test_shared_config_values_are_typed_and_persistent(self):
        self.mutate("set_config", **self.ref, schema=self.schema, key="theme", value="paper")
        self.mutate("set_config", **self.ref, schema=self.schema, key="open", value=False)
        self.store = SkillPreferences(self.root)
        self.assertEqual(self.state()["config"]["sample"]["values"], {"theme": "paper", "open": False})
        for key, value in [("theme", "unknown"), ("open", "false"), ("secret", "not-allowed"), ("extra", "x")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.mutate("set_config", **self.ref, schema=self.schema, key=key, value=value)

    def test_configuration_never_silently_migrates_version(self):
        self.mutate("set_config", **self.ref, schema=self.schema, key="theme", value="paper")
        with self.assertRaises(ValueError):
            self.mutate("set_config", skill_id="sample", version_ref="git:" + "b" * 40,
                        schema=self.schema, key="theme", value="blueprint")
        self.assertEqual(self.state()["config"]["sample"]["values"]["theme"], "paper")

    def test_subject_default_precedes_workspace_default(self):
        self.mutate("set_default", **self.ref)
        self.mutate("set_default", skill_id="subject-specific", version_ref="git:" + "b" * 40, subject="math")
        self.assertEqual(self.store.default_for(self.owner, self.workspace, "math")["skillId"], "subject-specific")
        self.assertEqual(self.store.default_for(self.owner, self.workspace, "history")["skillId"], "sample")
        self.mutate("set_default", skill_id=None, version_ref=None, subject="math")
        self.assertEqual(self.store.default_for(self.owner, self.workspace, "math")["skillId"], "sample")

    def test_dismiss_and_auto_activation_and_isolation(self):
        self.mutate("set_auto_activate", enabled=True)
        self.mutate("dismiss", skill_id="sample", dismissed=True)
        self.store = SkillPreferences(self.root)
        self.assertEqual(self.state()["dismissed"], ["sample"])
        self.assertTrue(self.state()["autoActivate"])
        for owner, workspace in [("different", self.workspace), (self.owner, "different")]:
            state = self.store.get(owner, workspace)
            self.assertEqual(state["dismissed"], [])
            self.assertFalse(state["autoActivate"])
        self.mutate("dismiss", skill_id="sample", dismissed=False)
        self.assertEqual(self.state()["dismissed"], [])

    def test_stale_revision_rejected(self):
        self.mutate("set_auto_activate", enabled=True)
        with self.assertRaises(PreferencesConflict):
            self.store.set_auto_activate(self.owner, self.workspace, 0, False)
        self.assertTrue(self.state()["autoActivate"])


if __name__ == "__main__":
    unittest.main()

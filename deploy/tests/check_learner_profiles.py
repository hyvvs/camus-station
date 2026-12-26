"""Exercise native path-local teaching data in disposable, explicit stores."""

import tempfile
import unittest
from pathlib import Path

from deeptutor.learning.models import KnowledgePoint, LearningModule
from deeptutor.learning.service import LearningService
from deeptutor.learning.storage import LearningConflictError, LearningStore
from deeptutor.learning.teaching import teaching_guidance


def preference(text, key="examples"):
    return dict(kind="preference", op="upsert", key=key, text=text,
                basis="learner_report", evidence=text)


class LearnerProfiles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.reopen()
        for subject in ("math", "ethics"):
            with self.service.store.transaction(subject, create=True) as tx:
                tx.progress.modules = [LearningModule(
                    id="m", name=subject, order=1, knowledge_points=[
                        KnowledgePoint(id=key, name=key, type="concept", module_id="m")
                        for key in ("shared", subject)
                    ],
                )]
                tx.touch()

    def reopen(self):
        self.service = LearningService(LearningStore(root=self.root))

    def current(self, subject="math"):
        return self.service.get_or_create(subject)

    def update(self, message, *updates, subject="math", version=None, turn="t1"):
        return self.service.record_learner_profile(
            subject, fields={}, session_id="s", turn_id=turn,
            learner_message=message, teaching_updates=list(updates),
            expected_revision=self.current(subject).version if version is None else version,
        )

    def test_scoped_correction_replay_and_withdrawal(self):
        math = "Show me a worked example."
        ethics = "Start with a question."
        corrected = "Give me a diagram first."
        first, _ = self.update(math, preference(math))
        self.update(ethics, preference(ethics), subject="ethics")
        edited, _ = self.update(corrected, preference(corrected), turn="t2")
        self.reopen()
        replay, changed = self.update(corrected, preference(corrected), version=first.version, turn="t2")
        self.assertEqual(changed, [])
        self.assertEqual(replay.version, edited.version)
        remove = dict(kind="preference", key="examples", op="remove")
        for stale in (preference(math), remove):
            with self.assertRaises(LearningConflictError):
                self.update(math, stale, version=first.version)
        item = self.current().learner_profile.teaching_preferences["examples"]
        self.assertEqual((item.text, item.evidence, item.turn_id), (corrected, corrected, "t2"))
        self.update("Remove that preference.", remove, turn="t3")
        self.reopen()
        self.assertFalse(self.current().learner_profile.teaching_preferences)
        other = self.current("ethics").learner_profile
        self.assertEqual(other.teaching_preferences["examples"].text, ethics)

    def test_observation_scope_and_source(self):
        tentative = dict(kind="observation", key="gaps", op="upsert",
                         text="May need to revisit the axes.", knowledge_point_id="shared")
        before = self.current()
        for invalid in (preference("Unstated"), dict(tentative, knowledge_point_id="ethics"),
                        dict(tentative, outcome="helped", strategy="diagram")):
            with self.assertRaises(ValueError):
                self.update("Try it.", invalid)
        self.assertEqual(self.current().version, before.version)
        after, fields = self.update("Try it.", tentative)
        self.assertEqual(fields, ["teaching_observations"])
        self.assertEqual(after.modules, before.modules)
        self.reopen()
        profile = self.current().learner_profile
        self.assertFalse(teaching_guidance(profile, "math")["teaching_observations"])
        note = teaching_guidance(profile, "shared")["teaching_observations"]["gaps"]
        self.assertEqual((note["basis"], note["outcome"]), ("tentative", "unknown"))
        self.assertFalse(profile.teaching_preferences)
        self.assertIsNone(self.current("ethics").learner_profile)

    def test_limits_are_atomic(self):
        items = [preference("Try diagrams.", f"key{i}") for i in range(6)]
        full, _ = self.update("Try diagrams.", *items)
        with self.assertRaises(ValueError):
            self.update("Add more.", preference("Add more.", "key1"), preference("Add more.", "extra"))
        self.reopen()
        self.assertEqual(full.learner_profile, self.current().learner_profile)
        self.assertEqual(full.version, self.current().version)

    def test_quoted_intake_clear(self):
        def intake(**kwargs):
            return self.service.record_learner_profile("math", **kwargs)

        initial, _ = intake(fields={"time_budget": "10 min", "prior_knowledge": "algebra"})
        revised, _ = intake(fields={"time_budget": "20 min"})
        request = dict(fields={}, clear_fields=["time_budget"], clear_request="Remove time")
        with self.assertRaises(ValueError):
            intake(**request, learner_message="Keep", expected_revision=revised.version)
        with self.assertRaises(LearningConflictError):
            intake(**request, learner_message="Remove time", expected_revision=initial.version)
        intake(**request, learner_message="Remove time", expected_revision=revised.version)
        self.reopen()
        profile = self.current().learner_profile
        self.assertEqual((profile.time_budget, profile.prior_knowledge), ("", "algebra"))


if __name__ == "__main__":
    unittest.main()

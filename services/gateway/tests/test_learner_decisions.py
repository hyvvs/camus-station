"""Real owner, vault, native verification and settings contract. No real learner data."""
import unittest
from unittest.mock import patch

import test_learner_settings as fixture
from credential_vault import RevisionConflict
from learner_settings import KIND


class Decisions(unittest.TestCase):
    setUp = fixture.TeachingTests.setUp
    post = fixture.TeachingTests.post
    setup_profile = fixture.TeachingTests.setup_profile

    def preview(self, evidence="a", **extra):
        return self.post("review", recipient=self.stage, fingerprint=evidence*64, **extra)

    def form(self, result, evidence="a"):
        return dict(recipient=self.stage, fingerprint=evidence*64,
                    **{k: result[k] for k in ("accessRevision", "revision", "proof", "subject")})

    def ledger(self):
        return self.base.vault.get(self.base.owner, KIND, "decisions")

    def test_preview_ignore_and_private_decline(self):
        self.assertFalse(self.preview()["enabled"])
        self.assertIsNone(self.ledger())
        self.post("enable", enabled=True, accessRevision=0)
        review = self.preview()
        self.assertEqual(self.preview(), review)
        self.assertIsNone(self.ledger())
        self.assertIsNone(self.base.vault.get(self.base.owner, KIND, "choices"))
        self.post("decline", **self.form(review))
        record = self.ledger()
        self.assertEqual(set(record["history"][0]), {"action","at","revision"})
        self.assertEqual(len(record["excluded"]), 1)
        self.assertNotIn("a"*64, str(record))
        self.assertNotIn("stage-1", str(record))
        self.assertEqual(self.post("inspect")["general"], {})
        self.assertTrue(self.preview()["handled"])
        self.post("decline", 409, **self.form(review))
        self.assertFalse(self.preview("b")["handled"])
        self.assertNotIn("excluded", self.post("inspect"))
        self.assertNotIn("history", self.post("state", recipient=self.stage))

    def test_restored_decisions_suppress_only_the_rejected_results(self):
        import sqlite3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from credential_vault import CredentialVault

        self.setup_profile()
        self.post("recommendations", accessRevision=1, reviewRevision=self.post("inspect")["reviewRevision"],
                  recommendations=True)
        self.post("decline", **self.form(self.preview()))
        preferences = self.post("inspect")

        def window():
            return self.post("window", recipient=self.stage)["window"]

        def recommend(fingerprint, action="recommend"):
            return self.post(action, recipient=self.stage, window=window(), fingerprint=fingerprint*64)

        recommend("a", "dismiss")
        recommend("b", "snooze")
        original = self.base.vault.list(self.base.owner, KIND)
        with TemporaryDirectory() as root:
            # SQLite's snapshot includes committed WAL pages. Reopen through
            # a new service instance using only the synthetic installation.
            source = sqlite3.connect(self.base.vault.path)
            dest = sqlite3.connect(Path(root) / "connections.sqlite3")
            try:
                source.backup(dest)
            finally:
                dest.close()
                source.close()
            restored = CredentialVault(Path(root), self.f.config.session_secret)
            with patch.object(self.f.app.state,"connection_vault",restored):
                self.assertEqual(preferences["history"], self.post("inspect")["history"])
                self.assertTrue(self.preview()["handled"])
                self.assertFalse(self.preview("b")["handled"])
                self.assertFalse(recommend("a")["available"])
                self.assertTrue(recommend("b")["snoozed"])
                self.assertTrue(recommend("c")["available"])
                with patch("time.time_ns", return_value=9_000_000_000_000_000_000):
                    self.assertTrue(recommend("b")["available"])
                    self.assertFalse(recommend("a")["available"])
                    self.assertTrue(self.preview()["handled"])
                self.assertEqual(original, restored.list(self.base.owner, KIND))
        self.assertEqual(original, self.base.vault.list(self.base.owner, KIND))

    def test_explicit_correction_and_undo_preserve_scope(self):
        key = self.setup_profile()
        scoped = self.preview(subject=key)
        self.assertEqual(scoped["values"], dict(approach="question", pace="step"))
        self.post("apply", field="pace", value="concise", **self.form(scoped))
        current = self.post("inspect")
        self.assertEqual(current["general"]["pace"], "step")
        self.assertEqual(current["subjects"][key]["values"]["pace"], "concise")
        self.assertEqual(current["history"][0]["changes"], {"pace":[None,"concise"]})
        self.assertTrue(current["canUndo"])
        result = self.post("undo", revision=3, accessRevision=1)
        self.assertEqual(result["focus"], key)
        self.assertNotIn("pace", result["subjects"][key]["values"])
        self.assertEqual(result["history"][0]["action"], "undo")
        self.assertFalse(result["canUndo"])
        self.assertTrue(self.preview()["handled"])
        self.post("undo", 409, revision=4, accessRevision=1)
        removed = self.post("forget", revision=4, accessRevision=1, subject=key)
        self.assertNotIn(key, str(removed))
        cleared = self.post("clear", revision=5, accessRevision=1, confirm="clear teaching preferences")
        self.assertEqual(cleared["history"], [])
        self.assertEqual(cleared["subjects"], {})
        self.assertTrue(self.preview()["handled"])
        self.assertNotIn("private physics", str(self.ledger()))

    def test_no_decision_after_pause_or_destination_revocation(self):
        self.setup_profile()
        draft = self.form(self.preview())
        self.f.denied["/api/stages/stage-1/manifest"] = 403
        self.post("decline", 403, **draft)
        self.f.denied.clear()
        before = self.ledger()
        for local in (True,False):
            if local:
                self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
            else:
                self.post("pause", accessRevision=2, recipient=self.stage, paused=False)
                self.post("enable", accessRevision=3, enabled=False)
            vault = self.base.vault
            with patch.object(vault, "get", wraps=vault.get) as read:
                self.assertNotIn("proof", self.preview())
                self.post("decline", 409, **draft)
                self.post("apply", 409, field="support", value="hint", **draft)
                self.assertFalse(any(c.args[1] == KIND and c.args[2] != "access" for c in read.call_args_list))
            self.assertEqual(before, self.ledger())
        self.post("enable", accessRevision=4, enabled=True)
        self.post("decline", 409, **draft)

    def test_cannot_retarget_decision_or_use_untrusted_fields(self):
        key = self.setup_profile()
        data = self.form(self.preview())
        for change in (dict(subject=key), dict(fingerprint="b"*64)):
            self.post("decline", 409, **{**data, **change})
        self.post("apply", 400, **data, field="diagnosis", value="untrusted")
        self.post("apply", 400, **data, field="pace", value="step", evidence={})
        self.post("review", 400, recipient=self.stage, fingerprint="private text")
        self.post("review", 400, recipient=self.chat, fingerprint="b"*64)
        self.post("save", revision=2, accessRevision=1, subject="", name="", values=dict(pace="concise"))
        self.post("apply", 409, **data, field="pace", value="step")
        self.assertEqual(self.post("inspect")["general"], {"pace":"concise"})

    def test_workspace_and_classroom_exclusions_are_independent(self):
        self.setup_profile()
        self.post("decline", **self.form(self.preview()))
        workspace = {"reference":self.chat["workspace"], "workspace":None}
        result = self.post("review", recipient=workspace, fingerprint="a"*64)
        self.assertFalse(result["handled"])
        self.post("apply", field="support", value="hint", **dict(self.form(result), recipient=workspace))
        self.assertTrue(self.post("review", recipient=workspace, fingerprint="a"*64)["handled"])
        self.assertEqual(self.post("state", recipient=self.chat)["values"]["support"], "hint")

    def test_competing_audit_write_rolls_back_both(self):
        self.setup_profile()
        b = self.base
        current = b.vault.get(b.owner, KIND, "choices")
        wrong = dict(self.ledger(), revision=0)
        with self.assertRaises(RevisionConflict):
            b.vault.put(b.owner, KIND, "choices", {}, 2, companion=("decisions",wrong))
        self.assertEqual(b.vault.get(b.owner, KIND, "choices"), current)
        self.assertEqual(self.ledger()["revision"], 2)

    def test_history_is_limited_but_exclusions_survive_rotation(self):
        self.setup_profile()
        self.post("decline", **self.form(self.preview()))
        for i in range(34):
            self.post("save", revision=3+i, accessRevision=1, subject="", name="",
                      values=dict(pace="step" if i%2 else "concise"))
        current = self.post("inspect")
        self.assertEqual(len(current["history"]), 32)
        self.assertTrue(self.preview()["handled"])
        self.post("undo", 409, revision=36, accessRevision=1)
        self.assertEqual(self.post("undo", revision=37, accessRevision=1)["general"]["pace"], "concise")

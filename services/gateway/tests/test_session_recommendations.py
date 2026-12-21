"""Synthetic settings, delayed worker callbacks and no durable learner outcomes."""
import asyncio
import inspect
import unittest
from unittest.mock import patch

from fastapi import HTTPException

import test_learner_settings as fixture
import source_turn
from learner_settings import KIND
from material_resolution import digest
from source_course import Courses


class Recommendations(unittest.TestCase):
    setUp = fixture.TeachingTests.setUp
    post = fixture.TeachingTests.post
    setup_profile = fixture.TeachingTests.setup_profile

    def enable(self, active=True):
        settings = self.post("inspect")
        return self.post("recommendations", accessRevision=settings["accessRevision"],
                         reviewRevision=settings["reviewRevision"], recommendations=active)

    def window(self):
        return self.post("window", recipient=self.stage)

    def form(self):
        return dict(recipient=self.stage, window=self.window()["window"], fingerprint="a"*64)

    def test_explicit_and_no_retrospective_window(self):
        self.assertFalse(self.window()["available"])
        # Keep all four consent transitions on the same simulated clock.
        with patch("time.time_ns", return_value=50_000_000_000):
            self.setup_profile()
        self.assertFalse(self.window()["available"])
        with patch("time.time_ns", return_value=100_000_000_000):
            self.enable()
            self.assertEqual(self.window()["since"], 100001)
        old = self.form()
        with patch("time.time_ns", return_value=150_000_000_000):
            self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
        with patch.object(self.base.vault, "get", wraps=self.base.vault.get) as read:
            self.assertFalse(self.window()["available"])
            self.post("dismiss", 409, **old)
            self.assertFalse(any(c.args[1:] in [(KIND, "recommendations"), (KIND, "choices")]
                                 for c in read.call_args_list))
        with patch("time.time_ns", return_value=200_000_000_000):
            self.post("pause", accessRevision=2, recipient=self.stage, paused=False)
        self.assertEqual(self.window()["since"], 200001)
        self.post("recommend", 409, **old)
        self.post("enable", enabled=False, accessRevision=3)
        self.assertFalse(self.window()["available"])
        self.post("enable", enabled=True, accessRevision=4)
        self.assertGreater(self.window()["since"], 200001)
        self.enable(False)
        self.assertFalse(self.window()["available"])
        self.assertEqual(self.post("inspect")["revision"], 2)

    def test_repeated_toggles_cannot_move_a_consent_boundary_backwards(self):
        with patch("time.time_ns", return_value=500_000_000_000):
            self.setup_profile()
            self.enable()
        with patch("time.time_ns", return_value=100_000_000_000):
            self.enable(False)
            self.enable()
            self.post("enable", enabled=False, accessRevision=1)
            self.post("enable", enabled=True, accessRevision=2)
            self.assertEqual(self.window()["since"],500001)
            self.post("recommend",409,**self.form())
        with patch("time.time_ns", return_value=600_000_000_000):
            self.assertTrue(self.post("recommend",**self.form())["available"])

    def test_snooze_expiry_dismissal_and_stale_writes(self):
        self.setup_profile()
        self.enable()
        old = self.form()
        self.post("save", revision=2, accessRevision=1, subject="", name="", values={"pace":"concise"})
        self.post("snooze", 409, **old)
        current = self.form()
        self.assertTrue(self.post("recommend", **current)["available"])
        self.post("snooze", **current)
        self.post("dismiss", 409, **current)
        self.assertTrue(self.post("recommend", **self.form())["snoozed"])
        with patch("time.time_ns", return_value=9_000_000_000_000_000_000):
            self.assertTrue(self.post("recommend", **self.form())["available"])
            self.post("dismiss", **self.form())
        self.assertFalse(self.post("recommend", **self.form())["available"])
        self.assertTrue(self.post("recommend", **dict(self.form(), fingerprint="b"*64))["available"])
        self.post("recommend", 400, **dict(self.form(), fingerprint="private"))
        self.post("dismiss", 400, answer="private", **self.form())
        self.post("window", 400, recipient=self.chat)
        record = self.base.vault.get(self.base.owner, KIND, "recommendations")
        self.assertNotIn("a"*64, str(record))
        self.assertNotIn(self.stage["reference"]["id"], str(record))
        self.assertNotIn("private", str(record))
        self.assertEqual(self.post("inspect")["revision"], 3)

    def test_subject_overrides_only_in_scope_and_pause_elsewhere_does_not_discard_results(self):
        key = self.setup_profile()
        self.enable()
        since = self.window()["since"]
        self.post("select", revision=2, accessRevision=1, recipient=self.stage, subject=key)
        result = self.post("recommend", **self.form())
        self.assertEqual(result["practice"], {"pace":"step","approach":"question"})
        self.assertNotIn("private physics", str(result))
        self.assertNotIn(key, str(result))
        self.post("pause", accessRevision=1, paused=True, recipient=self.chat)
        self.post("enable", accessRevision=2, enabled=True)
        self.assertEqual(self.window()["since"], since)
        self.post("select", revision=3, accessRevision=3, recipient=self.stage, subject="")
        self.assertEqual(self.post("recommend", **self.form())["practice"]["approach"], "example")

    def test_native_worker_blocks_after_resume_or_correction(self):
        self.setup_profile()
        seen = []
        original = source_turn.checked_generation

        async def watch(*args, **kwargs):
            result = await original(*args, **kwargs)
            seen.append(args[6])
            return result

        for action in ["resume", "correct"]:
            with patch.object(source_turn, "checked_generation", watch):
                self.base.call("generate", scope=self.base.review())
            guard = seen.pop()
            self.assertIsInstance(guard, source_turn.GenerationGuard)
            free = inspect.getclosurevars(guard.check_preferences).nonlocals
            self.assertFalse({"profile", "access", "values", "recipient"} & free.keys())
            async def delay():
                if action == "resume":
                    self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
                    self.post("pause", accessRevision=2, recipient=self.stage, paused=False)
                else:
                    self.post("save", accessRevision=3, revision=2, subject="", name="", values={})
            guard.verify = delay
            jobs = Courses()
            jobs.pending[digest("ticket")] = dict(owner="actor", run="run-test", lock=asyncio.Lock(),
                guard=guard, plan={"chapters":[]})
            claim = dict(ticket="ticket", owner="actor", run="run-test", step="content")
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(jobs.read(claim))
            self.assertEqual(raised.exception.status_code, 409)
            with self.assertRaises(HTTPException):
                asyncio.run(jobs.read(dict(claim, step="actions")))

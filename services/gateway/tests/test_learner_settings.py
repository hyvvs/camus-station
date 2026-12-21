"""Real owner, vault, native reference and source dispatch with synthetic services."""
import unittest
from unittest.mock import patch

import test_source_turn
from credential_vault import RevisionConflict
from learner_settings import CUES, KIND


class TeachingTests(unittest.TestCase):
    def setUp(self):
        self.base = b = test_source_turn.StudyGeneration()
        b.setUp()
        self.addCleanup(b.doCleanups)
        self.stage, self.f = b.stage, b.fixture
        self.chat = self.f.pointer("tutor", "conversation", "chat-1", "study")

    def post(self, action, code=200, **payload):
        response = self.f.client.post("/gateway/study-context/teaching/" + action, json=payload,
                                      headers=self.f.headers)
        self.assertEqual(response.status_code, code, response.text[:160])
        if code == 200:
            self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def setup_profile(self):
        self.post("enable", accessRevision=0, enabled=True)
        self.post("save", accessRevision=1, revision=0, subject="", name="",
                  values=dict(approach="example", pace="step"))
        result = self.post("save", accessRevision=1, revision=1, subject=None, name=" private  physics ",
                           values=dict(approach="question"))
        subject = result["focus"]
        self.assertEqual(result["subjects"][subject]["name"], "private physics")
        return subject

    def test_explicit_correction_inheritance_rename_and_forget(self):
        self.assertFalse(self.post("inspect")["enabled"])
        key = self.setup_profile()
        scoped = self.post("select", revision=2, accessRevision=1, recipient=self.stage, subject=key)
        self.assertEqual(scoped["values"], dict(approach="question", pace="step"))
        self.assertEqual(self.post("state", recipient=self.chat)["values"]["approach"], "example")
        self.post("save", revision=3, accessRevision=1, name="Math", subject=key, values=dict(support="hint"))
        scoped = self.post("state", recipient=self.stage)
        self.assertEqual(scoped["subjects"], {key:"Math"})
        self.assertEqual(scoped["values"], dict(approach="example", pace="step", support="hint"))
        self.post("move", revision=4, accessRevision=1, source="", target=key, field="pace")
        self.assertNotIn("pace", self.post("state", recipient=self.chat)["values"])
        self.assertIn("pace", self.post("state", recipient=self.stage)["values"])
        self.post("forget", revision=5, accessRevision=1, subject=key)
        self.assertEqual(self.post("state", recipient=self.stage)["subject"], "")
        self.assertEqual(self.post("inspect")["general"], {"approach":"example"})

    def test_stale_writes_pauses_and_clear(self):
        key = self.setup_profile()
        self.post("move", 400, revision=2, accessRevision=1, source=key, target="", field="approach")
        self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
        self.post("select", 409, revision=2, accessRevision=2, subject=key, recipient=self.stage)
        self.post("forget", 409, revision=1, accessRevision=2, subject=key)
        self.post("forget", 409, revision=2, accessRevision=1, subject=key)
        self.post("enable", accessRevision=2, enabled=False)
        self.post("enable", 409, accessRevision=2, enabled=True)
        self.post("clear", 400, revision=2, accessRevision=3, confirm="")
        result = self.post("clear", revision=2, accessRevision=3, confirm="clear teaching preferences")
        self.assertEqual((result["subjects"], result["general"]), ({}, {}))
        self.post("enable", accessRevision=3, enabled=True)
        self.assertTrue(self.post("state", recipient=self.stage)["paused"])
        self.assertEqual(self.post("state", recipient=self.chat)["values"], {})
        self.assertTrue(self.base.vault.get(self.base.owner, "provider", "teacher"))

    def test_off_and_paused_do_not_open_choices_even_for_generation(self):
        b = self.base
        self.setup_profile()
        self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
        with patch.object(b.vault, "get", wraps=b.vault.get) as read:
            self.assertNotIn("values", self.post("state", recipient=self.stage))
            b.call("generate", scope=b.review())
            self.post("enable", accessRevision=2, enabled=False)
            self.assertNotIn("subjects", self.post("state", recipient=self.chat))
            b.call("generate", scope=b.review())
            self.assertFalse(any(c.args[1:] == (KIND, "choices") for c in read.call_args_list))
        self.assertEqual(b.sent[0], b.sent[1])
        self.assertNotIn(CUES["pace"]["step"], str(b.sent))

    def test_stage_uses_only_effective_cues_and_discards_late_result(self):
        key = self.setup_profile()
        self.post("select", revision=2, accessRevision=1, recipient=self.stage, subject=key)
        b = self.base
        b.call("generate", scope=b.review())
        system = b.sent[0]["messages"][0]["content"]
        self.assertIn(CUES["approach"]["question"], system)
        self.assertIn(CUES["pace"]["step"], system)
        self.assertNotIn(CUES["approach"]["example"], system)
        self.assertNotIn(key, str(b.sent))
        b.after = lambda: self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
        b.call("generate", 409, scope=b.review())

    def test_stated_goals_and_examples_in_both_engines_and_undo(self):
        b, f, chat = self.base, self.f, self.chat
        key = self.setup_profile()
        for bad in ({"goal":"private text"}, {"interest":["music"]}, {"interest":"private physics"}):
            self.post("save", 400, revision=2, accessRevision=1, subject="", name="", values=bad)
        general = dict(goal="remember", interest="music")
        self.post("save", revision=2, accessRevision=1, subject="", name="", values=general)
        self.post("save", revision=3, accessRevision=1, subject=key, name="private physics",
                  values=dict(interest="sport", goal="explain"))
        self.post("select", revision=4, accessRevision=1, recipient=self.stage, subject=key)
        b.call("generate", scope=b.review())
        system = b.sent[-1]["messages"][0]["content"]
        self.assertIn(CUES["goal"]["explain"], system)
        self.assertIn("already in the allowed sources", system)
        self.assertIn("about sport", system)
        self.assertNotIn("about music", system)
        self.assertNotIn("private physics", str(b.sent))
        self.assertNotIn(key, str(b.sent))
        self.post("save", revision=5, accessRevision=1, subject=key, name="private physics",
                  values=dict(interest="material", goal="lesson"))
        b.call("generate", scope=b.review())
        self.assertNotIn("apply these preferences", str(b.sent[-1]))
        self.post("undo", revision=6, accessRevision=1)
        self.assertEqual(self.post("state", recipient=self.stage)["values"],
                         dict(interest="sport", goal="explain"))
        selected = f.client.post("/gateway/study-context/select", json=dict(chat, revision=f.body["revision"]),
                                 headers=f.headers)
        f.revision, f.context = selected.json()["revision"], chat
        f.save(f.pointer("classroom", "material", "material-1", None))
        b.opts.update(recipient=chat)
        b.answer = dict(excerpt="quote")
        b.call("generate", scope=b.review())
        system = b.sent[-1]["messages"][0]["content"]
        self.assertIn(CUES["goal"]["remember"], system)
        self.assertIn("about music", system)
        self.assertNotIn("about sport", system)
        b.after = lambda: self.post("save", revision=7, accessRevision=1, subject="", name="",
                                    values=dict(goal="exam", interest="history"))
        b.call("generate", 409, scope=b.review())
        self.post("pause", accessRevision=1, recipient=chat, paused=True)
        b.after = None
        b.call("generate", scope=b.review())
        self.assertNotIn("apply these preferences", str(b.sent[-1]))

    def test_goals_across_subjects_recheck_a_pending_practice_and_preserve_decisions(self):
        self.post("enable", enabled=True, accessRevision=0)
        self.post("recommendations", accessRevision=1,
                  reviewRevision=self.post("inspect")["reviewRevision"], recommendations=True)
        self.post("save", revision=0, accessRevision=1, subject="", name="",
                  values=dict(goal="remember", interest="music"))
        math = self.post("save", revision=1, accessRevision=1, subject=None, name="Mathematics",
                         values=dict(approach="principle", goal="use", interest="tech"))["focus"]
        philosophy = self.post("save", revision=2, accessRevision=1, subject=None, name="Philosophy",
                               values=dict(approach="question", interest="history"))["focus"]
        self.post("select", revision=3, accessRevision=1, recipient=self.stage, subject=math)
        self.post("select", revision=4, accessRevision=1, recipient=self.chat, subject=philosophy)

        def review(letter="f"):
            return dict(recipient=self.stage, fingerprint=letter*64,
                        window=self.post("window", recipient=self.stage)["window"])

        self.assertEqual(self.post("state", recipient=self.chat)["values"],
                         dict(approach="question", goal="remember", interest="history"))
        self.post("window", 400, recipient=self.chat)  # A conversation is not a graded path.
        self.post("dismiss", **review("a"))
        pending = review()
        first = self.post("recommend", **pending)
        self.assertEqual(first["practice"], dict(approach="principle", goal="use", interest="tech"))
        self.post("save", revision=5, accessRevision=1, subject=math, name="Mathematics",
                  values=dict(approach="principle", goal="exam", interest="material"))
        self.post("recommend", 409, **pending)
        second = self.post("recommend", **review())
        self.assertEqual(second["practice"], dict(approach="principle", goal="exam", interest="material"))
        self.post("undo", revision=6, accessRevision=1)
        self.assertEqual(self.post("recommend", **review()), first)
        self.assertFalse(self.post("recommend", **review("a"))["available"])
        state = self.post("forget", revision=7, accessRevision=1, subject=math)
        self.assertNotIn(math, str(state))
        self.assertEqual(self.post("recommend", **review())["practice"],
                         dict(goal="remember", interest="music"))
        self.assertEqual(self.post("state", recipient=self.chat)["subject"], philosophy)
        self.post("pause", accessRevision=1, recipient=self.stage, paused=True)
        self.assertEqual(self.post("window", recipient=self.stage), {"available":False})

    def test_chat_uses_general_and_rejects_stale_response(self):
        b, f, chat = self.base, self.f, self.chat
        self.setup_profile()
        selected = f.client.post("/gateway/study-context/select",json=dict(chat, revision=f.body["revision"]),headers=f.headers)
        f.revision, f.context = selected.json()["revision"], chat
        f.save(f.pointer("classroom","material","material-1",None))
        b.opts.update(recipient=chat)
        b.answer = dict(excerpt="quote")
        b.call("generate", scope=b.review())
        self.assertIn(CUES["approach"]["example"], b.sent[0]["messages"][0]["content"])
        b.after = lambda: self.post("save", revision=2, accessRevision=1, subject="", name="", values={})
        b.call("generate", 409, scope=b.review())

    def test_global_pause_before_dispatch_and_reenable(self):
        b = self.base
        self.setup_profile()
        bridge = self.f.app.state.provider_bridge
        original = bridge.handle

        async def change(*args, **kwargs):
            self.post("enable", accessRevision=1, enabled=False)
            return await original(*args, **kwargs)

        with patch.object(bridge, "handle", change):
            b.call("generate", 409, scope=b.review())
        self.assertEqual(b.sent, [])
        self.post("enable", accessRevision=2, enabled=True)
        b.call("generate", scope=b.review())
        self.assertIn(CUES["pace"]["step"], b.sent[0]["messages"][0]["content"])

    def test_revoked_destination_is_never_an_editor_shortcut(self):
        key = self.setup_profile()
        self.f.denied["/api/stages/stage-1/manifest"] = 403
        self.post("state", 403, recipient=self.stage)
        self.post("select", 403, revision=2, accessRevision=1, recipient=self.stage, subject=key)
        self.post("pause", 403, accessRevision=1, recipient=self.stage, paused=True)
        self.f.denied.clear()
        scoped = self.post("state", recipient=self.stage)
        self.assertEqual((scoped["subject"], scoped["paused"], scoped["revision"]), ("", False, 2))

    def test_guarded_access_and_owner(self):
        b = self.base
        self.setup_profile()
        profile = b.vault.get(b.owner, KIND, "choices")
        self.assertIsNone(b.vault.get("another", KIND, "choices"))
        self.post("enable", accessRevision=1, enabled=False)
        with self.assertRaises(RevisionConflict):
            b.vault.put(b.owner, KIND, "choices", {}, 2, requires=("access", 1))
        self.assertEqual(profile, b.vault.get(b.owner, KIND, "choices"))
        profile["nativeActor"]["id"] = "another"
        b.vault.put(b.owner, KIND, "choices", profile, 2)
        self.post("inspect", 409)

    def test_reject_undocumented_inputs(self):
        self.setup_profile()
        for values in ({"pace":"follow user notes"}, {"support":[]}, {"observations":"raw"}, []):
            self.post("save", 400, revision=2, accessRevision=1, subject="", name="", values=values)
        for name in ("", "PRIVATE PHYSICS", "a"*65, "bad\nlabel"):
            self.post("save", 400, revision=2, accessRevision=1, subject=None, name=name, values={})
        self.post("enable", 400, accessRevision=1, enabled=1)
        self.post("state", 400, recipient=self.base.session)
        self.post("state", 400)
        self.post("state", 400, recipient=self.chat, extra=True)
        self.assertEqual(self.post("inspect")["revision"], 2)

"""Real managed routes, no live model traffic or native transcript writes."""
from dataclasses import replace
import json
import unittest

import httpx
import test_source_turn as fixture


class SkillTrialTests(unittest.TestCase):
    def setUp(self):
        fixture.StudyGeneration.setUp(self)
        f = self.fixture
        f.app.state.skill_library.config = replace(f.config, local_workspace=True)
        self.body = {"engine":"tutor", "instructions":"Teach with questions.", "question":"How do we know?"}
        self.fields = {}
        self.after = None
        self.answer = "Which observation could you check?"
        self.sent = []

    def provider_response(self, request):
        self.assertEqual(str(request.url), "http://teacher.invalid/v1/chat/completions")
        data = json.loads(request.content)
        self.assertEqual(set(data), {"model","stream","messages"})
        self.assertEqual(data["model"], "study-a")
        self.assertFalse(data["stream"])
        intro, message = data["messages"]
        self.assertEqual([intro["role"],message["role"]], ["system","user"])
        self.assertNotIn("fixture", intro["content"])
        self.assertEqual(json.loads(message["content"]), {k:self.body[k] for k in ("instructions","question")})
        self.sent.append(data)
        if self.after:
            self.after()
        msg = dict(role="assistant",content=self.answer,**self.fields)
        return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

    def call(self, status=200, **extra):
        f = self.fixture
        path = "/gateway/skill-library/trial/" + ("run" if "review" in extra else "review")
        res = f.client.post(path, headers=f.headers, json={**self.body, **extra})
        self.assertEqual(res.status_code, status, res.text)
        self.assertNotIn("teacher.invalid", res.text)
        self.assertNotIn("fixture-quote", res.text)
        if status == 200:
            self.assertIn("no-store", res.headers["cache-control"])
        return res.json()

    def test_isolated_trial_both_engines_and_replay(self):
        for engine in ("tutor","classroom"):
            self.body["engine"] = engine
            before = len(self.sent)
            review = self.call()
            self.assertEqual(set(review), {"model","provider","review"})
            self.assertEqual(len(self.sent), before)
            self.assertEqual(self.call(review=review["review"]), {"answer":self.answer})
            self.call(409, review=review["review"])
            self.assertEqual(len(self.sent), before+1)
        self.assertFalse(self.fixture.jobs)

    def test_review_binds_all_fields_and_model(self):
        for key in ["history","memory","tools","model","workspace","actor","capabilities","messages"]:
            self.call(400, **{key:[]})
        for change in (dict(engine="classroom"),dict(instructions="new"),dict(question="different")):
            self.call(409, review=self.call()["review"], **change)
        self.call(400, instructions="---\nname: test")
        self.call(400, question=" " * 2001)
        token = self.call()["review"]
        self.vault.put(self.owner,"provider","teacher",self.provider,1)
        self.call(409, review=token)
        self.assertFalse(self.sent)

    def test_approval_expires_and_cannot_cross_sessions(self):
        from unittest.mock import patch
        with patch("skill_trial.monotonic", return_value=10):
            approval = self.call()["review"]
        with patch("skill_trial.monotonic", return_value=131):
            self.call(409, review=approval)
        approval = self.call()["review"]
        f = self.fixture
        cookie, _ = f.app.state.gateway_sessions.issue(f.config.authority_origin, "synthetic.native.session")
        f.client.cookies.clear()
        f.client.cookies.set(f.config.session_cookie, cookie)
        f.headers["X-CSRF-Token"] = f.client.get("/gateway/auth/csrf").json()["csrfToken"]
        self.call(409, review=approval)
        self.assertFalse(self.sent)

    def test_provider_change_cancels_pending_answer(self):
        import asyncio
        cancelled = []
        async def hold(request):
            self.provider_response(request)
            self.vault.put(self.owner,"provider","teacher",self.provider,1)
            try:
                await asyncio.sleep(10)
                self.fail("trial outlived its provider selection")
            finally:
                cancelled.append(True)
        self.fixture.app.state.provider_bridge.transport = httpx.MockTransport(hold)
        self.call(409, review=self.call()["review"])
        self.assertEqual(len(self.sent),1)
        self.assertEqual(cancelled,[True])

    def test_change_during_response_and_no_tools(self):
        self.fields = {"tool_calls":[{"id":"ignored"}]}
        self.call(422, review=self.call()["review"])
        self.fields = {}
        self.after = lambda: self.vault.put(self.owner,"provider","teacher",self.provider,1)
        self.call(409, review=self.call()["review"])
        self.assertEqual(len(self.sent), 2)

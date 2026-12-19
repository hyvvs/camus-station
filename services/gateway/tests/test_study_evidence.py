"""Only an explicitly selected source can reach one confirmed native destination."""
import hashlib
import unittest
from unittest.mock import patch

import httpx
import test_document_jobs as fixture


class StudyEvidence(unittest.TestCase):
    def setUp(self):
        f = self.fixture = fixture.DocumentJobs()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.save(f.pointer("classroom", "material", "material-1", None), f.pointer())
        self.original = f.record()
        self.sha = hashlib.sha256(f.content).hexdigest()
        self.stage = f.pointer("classroom", "stage", "stage-1", None)
        self.session = f.pointer("classroom", "workspace", "session-1", None)
        self.hit = dict(page=12, start=0, quote="fixture-quote", citationId="c"*64)
        self.result = dict(total=19, sha256=self.sha, text="fixture-quote unrelated paragraph",
                           chapters=["private heading"], citation=dict(self.hit, first=11,last=12),
                           coverage=dict(first=11,last=12,searchable=1))
        self.result["hits"] = [self.result["citation"]]
        self.opts = dict(recipient=self.stage, mode="sources-only", sha256=self.sha, first=11, last=12)

    def call(self, operation, status=200, **changes):
        f = self.fixture
        f.response = httpx.Response(200, json=self.result)
        f.body["document"]["options"] = {**self.opts, **changes}
        res = f.client.post("/gateway/study-context/materials/evidence/"+operation, json=f.body, headers=f.headers)
        self.assertEqual(res.status_code, status, res.text)
        for excluded in ("unrelated paragraph", "private heading", "synthetic-private", "user:"):
            self.assertNotIn(excluded, res.text)
        if status != 200:
            self.assertNotIn("fixture-quote",res.text)
        else:
            self.assertIn("no-store",res.headers["cache-control"])
        return res.json()

    def test_scoped_delivery(self):
        for recipient in [self.stage, self.session]:
            for mode in ["sources-only","allow-outside"]:
                options = dict(recipient=recipient, mode=mode)
                options["scope"] = self.call("open", **options)["scope"]
                results = self.call("search", query="fixture", **options)
                self.assertEqual(results["hits"], [self.hit])
                self.assertEqual(results["mode"], mode)
                self.assertFalse(results["complete"])
                result = self.call("verify", citation=self.hit, **options)
                self.assertEqual(result["citation"], self.hit)
        self.assertEqual(self.original,self.fixture.record())
        self.assertTrue(all(path.endswith(("/status","/search","/verify")) for path,_ in self.fixture.jobs))

    def test_cannot_broaden_range_or_mode_or_change_recipient(self):
        token = self.call("open")["scope"]
        for change in (dict(first=1),dict(last=13),dict(mode="allow-outside"),dict(recipient=self.session)):
            self.call("search",409,scope=token,query="fixture",**change)
        with patch("study_evidence.monotonic",return_value=float("inf")):
            self.call("search",409,scope=token,query="fixture")
        self.call("verify",409,scope=token,citation=dict(self.hit,page=13))
        self.call("vectors",404)
        self.call("open",400,mode="tools")
        self.call("open",416,first=True)
        self.call("open",400,recipient=None)
        self.assertEqual(len(self.fixture.jobs),1)

    def test_invalid_or_unrelated_native_result_never_delivered(self):
        token = self.call("open")["scope"]
        self.result["hits"].append(dict(self.hit,first=11,last=12,page=13))
        self.call("search",409,scope=token,query="fixture")
        self.result["text"]="other body"
        self.call("verify",409,scope=token,citation=self.hit)
        self.result["coverage"]["searchable"]=3
        self.call("search",409,scope=token,query="fixture")

    def test_recipient_change_during_read(self):
        f = self.fixture
        scope = self.call("open")["scope"]
        f.after = lambda:f.denied.update({"/api/stages/stage-1/manifest":403})
        self.call("search",403,scope=scope,query="fixture")
        self.assertEqual(len(f.jobs),2)
        f.denied.clear()
        f.after = lambda:f.denied.update({"/api/materials/material-1":404})
        self.call("verify",404,scope=scope,citation=self.hit)

    def test_empty_or_inherited_selection_does_not_dispatch(self):
        for mode in ("none","inherit"):
            f = self.fixture
            f.revision = f.body["revision"]
            f.save(mode=mode)
            self.call("open",409)
            self.assertFalse(f.jobs)

    def test_classroom_session_restricted_material(self):
        f = self.fixture
        f.revision = f.body["revision"]
        f.save(f.pointer("classroom","material","material-1","session-1"))
        self.call("open",409)
        token = self.call("open",recipient=self.session)["scope"]
        f.bad_owner = True
        self.call("search",502,scope=token,query="fixture",recipient=self.session)
        self.assertEqual(len(f.jobs),1)

    def test_lost_session_during_verification(self):
        f = self.fixture
        token = self.call("open")["scope"]
        f.after = lambda:f.app.state.gateway_sessions.revoke_all(f.config.local_subject)
        self.call("verify",401,scope=token,citation=self.hit)

    def test_private_conversation_scope(self):
        f = self.fixture
        chat = f.pointer("tutor","conversation","chat-1","study")
        r = f.client.post("/gateway/study-context/select",json=dict(chat, revision=f.body["revision"]),headers=f.headers)
        self.assertEqual(r.status_code,200,r.text)
        f.revision, f.context = r.json()["revision"], chat
        f.save(f.pointer("classroom","material","material-1",None))
        self.call("open",409)
        token = self.call("open", recipient=chat)["scope"]
        self.call("search", recipient=chat,scope=token,query="fixture")
        f.after = lambda:setattr(f,"alias",True)
        self.call("search",502,recipient=chat,scope=token,query="fixture")

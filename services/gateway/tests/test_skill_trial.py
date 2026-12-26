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

    def test_private_saved_copies(self):
        f = self.fixture
        def call(action, data, status=200):
            result = f.client.post("/gateway/skill-library/saved/"+action,json=data,headers=f.headers)
            self.assertEqual(result.status_code,status,result.text)
            if status == 200:
                self.assertIn("no-store",result.headers["cache-control"])
            return result.json()
        original = dict(kind="version",handle="my-study",description="Test",instructions="Private material")
        call("save",{**original,"destinations":["tutor"]},400)
        call("save",dict(kind="partner",text="Fake"),400)
        call("save",dict(kind="replies",text=" "),400)
        call("save",dict(kind="tutor",text="a"*131073),400)
        records = [original,{**original,"instructions":"Another version"}]
        trial=dict(kind="trial",engine="tutor",model="Example",provider="Local",instructions="Ask first",question="Why?",text="Think")
        for bad in [dict(engine="bad"),dict(path="no"),dict(question="a"*2001),dict(provider=None)]:
            call("save",{**trial,**bad},400)
        records.extend([trial,{**trial,"engine":"classroom"}])
        for kind in ("tutor","classroom","replies"):
            records.append(dict(kind=kind,text="Example <script>"))
        for kind in ("notes","lessons","skills","sessions"):
            call("save",dict(kind=kind,sourceId="../missing"),400)
            call("save",dict(kind=kind,sourceId="native",title="not stored"),400)
            records.append(dict(kind=kind,sourceId="native-01"))
        for kind in ("file","page"):
            link = dict(kind=kind,sourceId="chat_1",artifactId="a"*64)
            for invalid in [dict(sourceId="../other"),dict(artifactId="path"),dict(url="/files/outputs"),
                            dict(text="copy"),dict(sourceId=[]),dict(artifactId=None),
                            dict(label="a"*81),dict(label="line\nbreak")]:
                call("save",{**link,**invalid},400)
            records.append({**link,"label":"Experiment"})
        for record in records:
            call("save",record)
        index = call("list", {})
        self.assertEqual(len(index), len(records))
        for row, record in zip(index,reversed(records)):
            self.assertFalse({"instructions","text"} & set(row))
            key = dict(id=row["id"],revision=row["revision"])
            self.assertEqual(call("open",key),{**row,**record})
            call("remove",{**key,"revision":0},409)
            call("remove",key)
            call("open",key,409)
        self.assertEqual(call("list",{}),[])
        self.assertFalse(self.sent)

    def test_saved_items_require_private_session_and_fresh_access(self):
        f = self.fixture
        path = "/gateway/skill-library/saved/"
        value = dict(kind="replies",text="Private text only.")
        self.assertNotEqual(f.client.post(path+"save",json=value).status_code,200)
        saved = f.client.post(path+"save",json=value,headers=f.headers).json()
        ref = dict(id=saved["id"],revision=saved["revision"])
        library = f.app.state.skill_library
        original = library.config
        for changes in (dict(local_workspace=False),dict(continuous_frontend=False),
                        dict(local_subject="different")):
            library.config = replace(original,**changes)
            for action,body in [("list",{}),("open",ref),("remove",ref),("save",value)]:
                result = f.client.post(path+action,json=body,headers=f.headers)
                self.assertEqual(result.status_code,403)
                self.assertNotIn(value["text"],result.text)
        library.config = original
        cookie, _ = f.app.state.gateway_sessions.issue(f.config.authority_origin, "synthetic.native.session")
        f.client.cookies.clear()
        f.client.cookies.set(f.config.session_cookie, cookie)
        self.assertNotEqual(f.client.post(path+"remove",json=ref,headers=f.headers).status_code,200)
        f.headers["X-CSRF-Token"] = f.client.get("/gateway/auth/csrf").json()["csrfToken"]
        answer = f.client.post(path+"open",json=ref,headers=f.headers).json()
        self.assertEqual(answer["text"],value["text"])
        self.assertFalse(self.sent)

    def test_saved_index_boundary_and_other_owner(self):
        vault = self.fixture.app.state.connection_vault
        for seq in range(24):
            vault.put("one","skill-shelf",str(seq),{"text":str(seq)},0)
        vault.put("one","skill-shelf","20",{},1)
        vault.put("two","skill-shelf","23",{"text":"other"},0)
        page = vault.creations("one","skill-shelf")
        self.assertEqual(len(page),20)
        page += vault.creations("one","skill-shelf",page[-1]["id"])
        self.assertEqual([r["text"] for r in page],[str(i) for i in reversed(range(24)) if i!=20])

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

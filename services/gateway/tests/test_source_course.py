"""Synthetic gateway and planner checkpoint transport. No external provider or user data."""
import json
import unittest

import httpx
import test_source_turn as fixtures


class CourseCases(unittest.TestCase):
    setUp = fixtures.StudyGeneration.setUp
    provider_response = fixtures.StudyGeneration.provider_response
    setup_library = fixtures.StudyGeneration.setup_library
    library = fixtures.StudyGeneration.library

    def post(self, action, status=200, **values):
        f = self.fixture
        res = f.client.post("/gateway/study-context/materials/course/"+action,headers=f.headers,
                            json=dict(stage="stage-generated",**values))
        self.assertEqual(res.status_code,status,res.text)
        if status != 200:
            self.assertNotIn("fixture-quote",res.text)
        return res

    def course(self, fail=False):
        self.setup_library(False)
        f = self.fixture
        one = self.answer
        self.answer = {"sections":[one]}
        self.result["page"] = self.hit["page"]
        f.response = httpx.Response(200,json=self.result)
        self.library("course-review",409)
        self.assertFalse(self.sent)
        original = f.service.transport
        async def handle(req):
            path = req.url.path
            if path=="/api/camus-source":
                if req.method=="GET":
                    return httpx.Response(200,json={"sourceCourse":1})
                data = self.lease = {"ticket":req.headers["x-camus-course"],
                    "owner":"user:"+f.config.local_subject,"run":"run-protected"}
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=f.app),
                                              base_url="http://gateway") as client:
                    async def step(name,status=200,**changes):
                        res = await client.post("/internal/study/course",json={**data,"step":name,**changes})
                        self.assertEqual(res.status_code,status,res.text)
                        return res.json()
                    await step("claim",409)
                    await step("start",409,owner="other")
                    await step("start")
                    await step("start",409)
                    await step("claim",409,run="run-foreign")
                    await step("search_web",409)
                    self.assertEqual(await step("claim"),{})
                    self.assertNotIn("fixture-quote",str(await step("outline")))
                    plan = await step("content")
                    if fail:
                        f.content = b'x'*54
                        await step("actions",409)
                        return httpx.Response(409)
                scenes = []
                for item in plan["chapters"]:
                    outline = item["outline"]
                    actions = [] if outline["type"]=="quiz" else [
                        dict(type="spotlight",id="focus-"+outline["id"],elementId="passage-1")]
                    scenes.append(dict(id="scene-"+outline["id"],type=outline["type"],
                                       content=item["content"],actions=actions))
                self.document = dict(stage=dict(id="stage-generated",agentIds=["camus-guide","camus-reader"]),
                                     scenes=scenes,outline=dict(generationComplete=True))
                return httpx.Response(202,json={"id":data["run"]})
            if path=="/api/generation-runs/run-protected":
                return httpx.Response(200,json=dict(run=dict(id="run-protected",stageId="stage-generated",state="completed")))
            if path=="/api/stages/stage-generated":
                return httpx.Response(200,json=self.document)
            return await original.handle_async_request(req)

        f.service.transport = httpx.MockTransport(handle)
        self.library("course-review",400,mode="allow-outside")
        key = self.library("course-review")["scope"]
        self.library("lesson",409,scope=key)
        result = self.library("course",409 if fail else 200,scope=key)
        self.assertFalse(f.app.state.source_courses.pending)
        if not fail:
            self.assertEqual(result["lessonId"],"stage-generated")
        self.answer = one
        self.question = dict(question=self.opts["question"],agents=["camus-guide","camus-reader"])

    ask = fixtures.StudyGeneration.ask

    def chat_status(self, action="status", **options):
        f = self.fixture
        res = f.client.post("/gateway/study-context/materials/chat/"+action,headers=f.headers,
                            json=dict(recipient=self.opts["recipient"],**options))
        self.assertEqual(res.status_code,200,res.text)
        return res.json()

    def remember(self):
        self.setup_library()
        f = self.fixture
        self.result["page"] = self.hit["page"]
        f.response = httpx.Response(200,json=self.result)
        key = self.library("pin-review",remember=True)["scope"]
        self.library("pin",409,scope=key)
        self.library("pin",scope=key,remember=True)
        self.assertNotIn("fixture-quote",str(self.vault.list(self.owner,"study-permission")))
        f.app.state.bound_chats.grants.clear()

    def test_remember_on_new_worker_and_forget(self):
        self.remember()
        self.ask(409)
        status = self.chat_status()
        self.assertTrue(status["remembered"])
        self.assertIn("fixture-quote",self.ask()["text"])
        self.chat_status("disconnect",revision=status["revision"])
        self.assertFalse(self.vault.list(self.owner,"study-permission"))
        self.assertFalse(self.chat_status()["bound"])

    def test_changed_page_model_and_wrong_marker_cannot_resume(self):
        self.remember()
        f = self.fixture
        old = self.handle
        self.handle = "d"*64
        self.assertFalse(self.chat_status()["remembered"])
        self.handle = old
        f.response = httpx.Response(200,json=dict(self.result,text="other page"))
        self.assertFalse(self.chat_status()["remembered"])
        f.response = httpx.Response(200,json=self.result)
        self.views["tutor"]["changed"]=True
        self.assertFalse(self.chat_status()["remembered"])
        self.ask(409)
        self.assertFalse(self.sent)

    def test_planner_revocation(self):
        self.course(True)
        self.assertFalse(self.post("status").json()["bound"])

    def test_planner_discussion_and_tools(self):
        self.course()
        self.assertEqual(len(self.sent),1)
        self.assertNotIn("fixture-quote",str(self.vault.list(self.owner,"study-permission")))
        for key in ("tools","history","model","web_search","memory","whiteboard","passage"):
            self.post("discuss",400,**self.question,**{key:[]})
        self.post("discuss",400,**dict(self.question,agents=["unknown"]))
        res = self.post("discuss",**self.question)
        self.assertTrue(res.headers["content-type"].startswith("text/event-stream"))
        events = [json.loads(line[6:]) for line in res.text.splitlines() if line]
        self.assertEqual([x["type"] for x in events],["agent_start","text_delta","agent_end"]*2+["cue_user","done"])
        self.assertEqual(events[0]["data"]["agentId"],"camus-guide")
        self.assertEqual(events[3]["data"]["agentId"],"camus-reader")
        self.assertIn("fixture-quote",events[4]["data"]["content"])
        self.assertNotIn("unrelated paragraph",res.text)
        self.assertEqual(len(self.sent),2)
        self.document["scenes"][0]["title"]="Edited"
        self.post("discuss",409,**self.question)
        status = self.post("status").json()
        self.post("revoke",409,revision="stale")
        self.post("revoke",revision=status["revision"])
        self.assertFalse(self.post("status").json()["bound"])
        self.post("discuss",409,**self.question)
        self.assertEqual(len(self.sent),2)
        self.assertEqual(self.original,self.fixture.record())

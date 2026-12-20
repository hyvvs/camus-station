"""Synthetic gateway and planner checkpoint transport. No external provider or user data."""
import json
import unittest

import httpx
import test_source_turn as fixtures


async def step_in_worker(app, lease, quiz):
    worker = app.state.source_courses
    await worker.read(dict(lease, step="claim"))
    plan = await worker.read(dict(lease, step="actions"))
    assert plan["chapters"][-1]["content"]==quiz["content"]


class PlannerCancellation(unittest.IsolatedAsyncioTestCase):
    async def test_poll_rechecks_permission_and_never_retries_refusal(self):
        import asyncio
        from fastapi import HTTPException
        from source_course import _read_job
        from unittest.mock import AsyncMock, patch

        guard = AsyncMock()
        client = AsyncMock()
        grant = {"lock":asyncio.Lock(), "guard":guard}
        for status in (401,403,404,409):
            client.get.return_value = httpx.Response(status)
            with self.assertRaises(HTTPException):
                await _read_job(client, "/run", grant)
        self.assertEqual(client.get.await_count, 4)
        with patch("source_course.asyncio.sleep", new_callable=AsyncMock) as sleep:
            client.get.return_value = httpx.Response(502)
            with self.assertRaises(HTTPException):
                await _read_job(client, "/run", grant)
            self.assertEqual(sleep.await_count, 6)
            self.assertEqual(client.get.await_count, 11)
            guard.side_effect = [None, HTTPException(409)]
            with self.assertRaises(HTTPException):
                await _read_job(client, "/run", grant)
            self.assertEqual(client.get.await_count, 12)
            guard.side_effect = None
            client.get.side_effect = asyncio.CancelledError
            with self.assertRaises(asyncio.CancelledError):
                await _read_job(client, "/run", grant)
            self.assertEqual(client.get.await_count, 13)

    async def test_cancel_during_source_check_denies_queued_and_replacement_workers(self):
        import asyncio
        from fastapi import HTTPException
        from source_course import Courses

        entered, release = asyncio.Event(), asyncio.Event()

        async def guard():
            entered.set()
            await release.wait()

        planner = Courses()
        request = dict(ticket="t"*64, owner="owner", run="run-test", step="content")
        from material_resolution import digest
        planner.pending[digest(request["ticket"])] = dict(owner="owner", run="run-test",
            guard=guard, lock=asyncio.Lock(), plan={"content":"private passage"})
        async with asyncio.timeout(5):
            active = asyncio.create_task(planner.read(request))
            await entered.wait()
            queued = asyncio.create_task(planner.read(dict(request,step="actions")))
            await asyncio.sleep(0)
            planner.pending.clear()
            release.set()
            results = await asyncio.gather(active, queued, Courses().read(request), return_exceptions=True)
        for refusal in results:
            self.assertIsInstance(refusal, HTTPException)
            self.assertEqual(refusal.status_code, 409)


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

    def draft(self, action, status=200, **values):
        f = self.fixture
        res = f.client.post("/gateway/study-context/materials/course/"+action, headers=f.headers,
                            json=dict(stage="stage-1", **values))
        self.assertEqual(res.status_code, status, res.text)
        return res.json()

    def test_explicit_renewal_uses_same_ticket_run_and_plan(self):
        self.course(paused=True)
        record, = self.vault.list(self.owner, "study-draft")
        for private in [self.lease["ticket"], "fixture-quote", self.opts["question"]]:
            self.assertNotIn(private, str(record))
        draft, = self.draft("status")["drafts"]
        data = dict(run=draft["run"], revision=draft["revision"])
        self.post("review-draft",409,**data)
        self.draft("resume",409,scope="absent",**data)
        review = self.draft("review-draft",**data)
        self.assertEqual(review["count"],1)
        self.assertIn("fixture-quote",review["quote"])
        self.document["scenes"][0]["content"]["edit"] = "student edit"
        self.draft("resume",409,scope=review["scope"],**data)
        del self.document["scenes"][0]["content"]["edit"]
        self.assertEqual(self.retries,0)
        review = self.draft("review-draft",**data)
        self.assertEqual(self.draft("resume",scope=review["scope"],**data),{"lessonId":"stage-generated"})
        self.draft("resume",409,scope=review["scope"],**data)
        self.assertFalse(self.vault.list(self.owner,"study-draft"))
        self.assertEqual((self.admissions,self.retries,len(self.sent)),(1,1,1))
        self.post("discuss",**self.question)

    def test_lost_completion_response_does_not_repeat_the_retry_or_model(self):
        self.course(paused=True)
        draft, = self.draft("status")["drafts"]
        data = dict(run=draft["run"], revision=draft["revision"])
        stale = self.draft("review-draft",**data)
        self.document["scenes"].append(self.quiz)
        self.document["outline"]["generationComplete"] = True
        self.draft("resume",409,scope=stale["scope"],**data)
        review = self.draft("review-draft",**data)
        self.assertEqual(review["count"],2)
        self.assertEqual(self.draft("resume",scope=review["scope"],**data),{"lessonId":"stage-generated"})
        self.assertEqual((self.admissions,self.retries,len(self.sent)),(1,0,1))
        self.assertTrue(self.post("status").json()["bound"])

    def test_edition_change_after_review_keeps_the_saved_scene(self):
        self.course(paused=True)
        draft, = self.draft("status")["drafts"]
        data = dict(run=draft["run"], revision=draft["revision"])
        review = self.draft("review-draft",**data)
        self.fixture.content = b'x'*54
        self.draft("resume",409,scope=review["scope"],**data)
        self.assertEqual(len(self.document["scenes"]),1)
        self.assertEqual(self.retries,0)

    def test_changed_model_and_dismissed_link_cannot_resume(self):
        self.course(paused=True)
        draft, = self.draft("status")["drafts"]
        data = dict(run=draft["run"], revision=draft["revision"])
        review = self.draft("review-draft",**data)
        self.views["classroom"]["allowUserKeys"] = False
        self.draft("resume",409,scope=review["scope"],**data)
        self.draft("dismiss",**data)
        self.views["classroom"]["allowUserKeys"] = True
        self.draft("resume",409,scope=review["scope"],**data)
        self.assertEqual((self.admissions,self.retries,len(self.sent)),(1,0,1))
        self.assertEqual(len(self.document["scenes"]),1)

    def course(self, fail=False, *, restart=False, paused=False, stop_at_outline=False):
        self.setup_library(False)
        f = self.fixture
        one = self.answer
        self.answer = {"sections":[one]}
        self.result["page"] = self.hit["page"]
        f.response = httpx.Response(200,json=self.result)
        self.library("course-review",409)
        self.assertFalse(self.sent)
        self.install_planner(fail, restart, paused, stop_at_outline)
        self.library("course-review",400,mode="allow-outside")
        key = self.library("course-review")["scope"]
        self.library("lesson",409,scope=key)
        result = self.library("course",409 if fail or paused else 200,scope=key)
        self.assertFalse(f.app.state.source_courses.pending)
        if not fail and not paused:
            self.assertEqual(result["lessonId"],"stage-generated")
        self.answer = one
        self.question = dict(question=self.opts["question"],agents=["camus-guide","camus-reader"])

    def install_planner(self, fail=False, restart=False, paused=False, stop_at_outline=False):
        f = self.fixture
        self.retries = 0
        self.admissions = self.polls = self.stage_reads = 0
        original = f.service.transport
        async def handle(req):
            path = req.url.path
            if path=="/api/camus-source":
                if req.method=="GET":
                    return httpx.Response(200,json={"sourceCourse":1})
                self.admissions += 1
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
                    if stop_at_outline:
                        await step("outline", 409)
                        return httpx.Response(409)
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
                        dict(type="spotlight",id="focus-"+outline["id"],elementId="passage-"+str(outline["order"]))]
                    scenes.append(dict(id="scene-"+outline["id"],type=outline["type"],
                                       content=item["content"],actions=actions))
                self.document = dict(stage=dict(id="stage-generated",agentIds=["camus-guide","camus-reader"]),
                                     scenes=scenes,outline=dict(generationComplete=True))
                if paused:
                    self.quiz = scenes.pop()
                    self.document["outline"]["generationComplete"] = False
                return httpx.Response(202,json={"id":data["run"]})
            if path=="/api/generation-runs/run-protected/retry":
                self.retries += 1
                self.assertEqual(req.method,"POST")
                await step_in_worker(f.app, self.lease, self.quiz)
                self.document["scenes"].append(self.quiz)
                self.document["outline"]["generationComplete"] = True
                return httpx.Response(200,json={})
            if path=="/api/generation-runs/run-protected":
                self.polls += 1
                if paused and not self.retries and not self.document["outline"]["generationComplete"]:
                    return httpx.Response(200,json=dict(run=dict(id="run-protected",stageId="stage-generated",state="paused")))
                if restart and self.polls == 1:
                    raise httpx.ReadError("worker restarted")
                return httpx.Response(200,json=dict(run=dict(id="run-protected",stageId="stage-generated",state="completed")))
            if path=="/api/stages/stage-generated":
                self.stage_reads += 1
                if restart and self.stage_reads == 1:
                    return httpx.Response(503)
                return httpx.Response(200,json=self.document)
            return await original.handle_async_request(req)

        f.service.transport = httpx.MockTransport(handle)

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

    def test_worker_reconnects_to_the_same_job(self):
        self.course(restart=True)
        self.assertEqual((self.admissions, self.polls, self.stage_reads), (1, 2, 2))

    def test_planner_revocation(self):
        self.course(True)
        self.assertFalse(self.post("status").json()["bound"])

    def test_course_roles_outline_and_regeneration_are_part_of_permission(self):
        from copy import deepcopy
        self.course()
        original = deepcopy(self.document)
        for area, field, value in [
            ("stage", "agentIds", ["camus-reader"]),
            ("stage", "generatedAgentConfigs", [{"id":"camus-guide","role":"student"}]),
            ("outline", "producerRef", "other-run"),
            ("outline", "outlines", [{"title":"Other lesson"}]),
            ("outline", "generationComplete", False),
        ]:
            with self.subTest(field=field):
                self.document = deepcopy(original)
                self.document[area][field] = value
                self.post("discuss", 409, **self.question)
        self.assertEqual(len(self.sent),1)
        self.document = original
        self.document["stage"].update(name="Renamed", updatedAt=32)
        self.document["outline"]["updatedAt"] = 32
        self.post("discuss", **self.question)
        self.assertEqual(len(self.sent),2)

    def test_regeneration_during_answer_discards_the_reply(self):
        self.course()
        self.after = lambda: self.document["outline"].update(producerRef="different-run")
        self.post("discuss", 409, **self.question)
        self.assertEqual(len(self.sent), 2)
        self.post("discuss", 409, **self.question)
        self.assertEqual(len(self.sent), 2)

    def test_revoke_discussion_while_provider_is_working(self):
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        self.course()
        revision = self.post("status").json()["revision"]
        started, stopped = Event(), Event()

        async def hold(request):
            self.provider_response(request)
            started.set()
            try:
                await asyncio.sleep(12)
                self.fail("Provider outlived the revoked course permission")
            finally:
                stopped.set()

        self.fixture.app.state.provider_bridge.transport = httpx.MockTransport(hold)
        with ThreadPoolExecutor(max_workers=1) as pool:
            answer = pool.submit(self.post, "discuss", 409, **self.question)
            self.assertTrue(started.wait(5))
            self.post("revoke", revision=revision)
            response = answer.result(timeout=8)
        self.assertTrue(stopped.is_set())
        self.assertNotIn("text/event-stream", response.headers["content-type"])
        self.assertFalse(self.post("status").json()["bound"])
        self.post("discuss", 409, **self.question)
        self.assertEqual(len(self.sent), 2)

    def test_discussion_handles_are_separate_from_inference_grants(self):
        import re
        self.course()
        reply = self.post("discuss", **self.question).text
        guide, reader = re.findall("Camus ref ([a-f0-9]{24})", reply)
        self.assertEqual(guide, reader)
        self.assertNotIn("fixture-quote",str(self.vault.list(self.owner,"study-reference")))
        status = self.post("status").json()
        self.post("revoke",revision=status["revision"])
        f = self.fixture

        def open_ref(status=200):
            response = f.client.post("/gateway/study-context/materials/citation",headers=f.headers,
                                     json=dict(reference=reader))
            self.assertEqual(response.status_code, status, response.text)
            return response.json()

        self.assertEqual(open_ref()["excerpt"], "fixture-quote")
        stage = f.pointer("classroom", "stage", "stage-generated", None)
        response = f.client.post("/gateway/study-context/materials/citation",headers=f.headers,
                                 json=dict(recipient=stage))
        self.assertEqual(response.json()["discussions"][0]["code"], reader)
        self.document["scenes"][0]["title"]="Learner edit"
        self.assertTrue(open_ref()["changed"])
        f.content = b'x'*54
        open_ref(409)
        self.assertFalse(self.post("status").json()["bound"])
        self.assertEqual(len(self.sent),2)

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
        self.assertEqual(events[1]["data"]["content"].splitlines()[0],
                         "Which term completes this sentence? ▢-quote")
        self.assertEqual(events[4]["data"]["content"].splitlines()[0], "fixture-quote")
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

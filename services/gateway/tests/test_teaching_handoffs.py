"""Paused and queued work under independent sessions. Synthetic providers only."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import bound_chats
from learner_settings import CUES, KIND
import test_path_reassessment as paths
import test_source_course as courses


class Handoffs(unittest.TestCase):
    post = paths.TeachingPrivacy.post
    prepare = paths.TeachingPrivacy.prepare
    setup_profile = paths.TeachingPrivacy.setup_profile
    assert_private = paths.TeachingPrivacy.assert_private

    def device(self):
        f = self.f
        client = TestClient(f.app, base_url=f.config.authority_origin)
        self.addCleanup(client.close)
        token, _ = f.app.state.gateway_sessions.issue(f.config.authority_origin, "synthetic.native.session")
        client.cookies.set(f.config.session_cookie, token)
        headers = {"Origin": f.config.authority_origin,
                   "X-CSRF-Token": client.get("/gateway/auth/csrf").json()["csrfToken"]}

        def write(action, **data):
            return client.post("/gateway/study-context/teaching/"+action, json=data, headers=headers)
        return write

    def paused(self):
        c = self.prepare(courses.CourseCases())
        c.course(paused=True)
        draft, = c.draft("status")["drafts"]
        return c, dict(run=draft["run"], revision=draft["revision"])

    def test_original_lesson_stops_at_first_checkpoint_after_correction(self):
        c = self.prepare(courses.CourseCases())
        second = self.device()
        worker = self.f.app.state.source_courses
        read = worker.read
        stopped = []

        async def change(data):
            if data["step"] == "outline":
                saved = await asyncio.to_thread(second, "save", accessRevision=1, revision=2,
                                                subject="", name="", values=dict(pace="concise"))
                self.assertEqual(saved.status_code, 200)
                with self.assertRaises(HTTPException) as caught:
                    await read(data)
                stopped.append(caught.exception.status_code)
                raise HTTPException(409, "Interrupted")
            return await read(data)

        with patch.object(worker, "read", change):
            c.course(fail=True, stop_at_outline=True)
        self.assertEqual(stopped, [409])
        self.assertEqual(len(c.sent), 1)
        self.assertTrue(c.draft("status")["drafts"])
        self.assert_private(c.vault.list(c.owner, "study-draft"))

    def test_legacy_and_watched_clients_reject_overlapping_reads(self):
        c = self.prepare(courses.CourseCases())
        second = self.device()
        service = self.f.app.state.teaching_settings
        edit = service.edit

        async def pause_before_return(*args):
            result = await edit(*args)
            if args[1] == "state":
                saved = await asyncio.to_thread(second, "pause", accessRevision=result["accessRevision"],
                                                recipient=c.stage, paused=not result["paused"])
                self.assertEqual(saved.status_code, 200)
            return result

        for flags in ({}, {"watchChanges":True}):
            with patch.object(service, "edit", pause_before_return):
                self.post("state", 409, recipient=c.stage, **flags)
        state = self.post("state", recipient=c.stage)
        self.assertNotIn("changeId", state)
        self.assertFalse(state["paused"])
        self.assertEqual(state["values"]["pace"], "step")
        self.post("enable", 400, enabled=False, accessRevision=3, watchChanges=True)
        self.assertTrue(self.post("inspect")["enabled"])

    def test_correct_then_pause_while_draft_review_is_open(self):
        c, data = self.paused()
        second = self.device()
        original = c.vault.list(c.owner, "study-draft")
        for action, payload in (
            ("save", dict(revision=2, subject="", name="", values=dict(pace="concise"))),
            ("pause", dict(recipient=c.stage, paused=True)),
        ):
            scope = c.draft("review-draft", **data)["scope"]
            self.assertEqual(second(action, accessRevision=1, **payload).status_code, 200)
            c.draft("resume", 409, scope=scope, **data)
            self.assertEqual(c.vault.list(c.owner, "study-draft"), original)
            self.assertEqual(c.retries, 0)
        # Re-review is explicit. No need to reopen a profile or regenerate the lesson.
        with patch.object(c.vault, "get", wraps=c.vault.get) as read:
            fresh = c.draft("review-draft", **data)["scope"]
            self.assertEqual(c.draft("resume", scope=fresh, **data)["lessonId"], "stage-generated")
            self.assertFalse(any(call.args[1] == KIND for call in read.call_args_list))
        self.assertEqual((c.retries, len(c.sent)), (1, 1))
        self.assert_private(c.document)

    def test_queued_steps_do_not_outlive_opt_out_and_reenable(self):
        c, data = self.paused()
        second = self.device()
        original = c.vault.list(c.owner, "study-draft")
        scope = c.draft("review-draft", **data)["scope"]
        checked = []

        async def interrupted(app, lease, quiz):
            worker = app.state.source_courses
            await worker.read(dict(lease, step="claim"))
            grant, = worker.pending.values()
            async with grant["lock"]:
                pending = [asyncio.create_task(worker.read(dict(lease, step=name)))
                           for name in ("agents", "outline", "content", "actions", "narration")]
                await asyncio.sleep(0)
                for revision, enabled in ((1, False), (2, True)):
                    response = await asyncio.to_thread(second, "enable", enabled=enabled, accessRevision=revision)
                    self.assertEqual(response.status_code, 200)
            for result in await asyncio.gather(*pending, return_exceptions=True):
                self.assertIsInstance(result, HTTPException)
                checked.append(result.status_code)
            raise HTTPException(409, "Interrupted")

        with patch.object(courses, "step_in_worker", interrupted):
            c.draft("resume", 409, scope=scope, **data)
        self.assertEqual(checked, [409]*5)
        self.assertFalse(self.f.app.state.source_courses.pending)
        self.assertEqual(c.vault.list(c.owner, "study-draft"), original)
        self.assertEqual(len(c.sent), 1)
        self.assertEqual(len(c.document["scenes"]), 1)

    def test_reopened_chat_checks_after_model_and_before_citation(self):
        c = self.prepare(courses.CourseCases())
        c.remember()
        self.assertTrue(c.chat_status()["remembered"])
        second = self.device()
        generate = bound_chats.checked_generation

        async def interrupt(*args, **kwargs):
            result = await generate(*args, **kwargs)
            response = await asyncio.to_thread(second, "enable", enabled=False, accessRevision=1)
            self.assertEqual(response.status_code, 200)
            return result

        before = c.vault.list(c.owner, "study-citation")
        with patch.object(bound_chats, "checked_generation", interrupt):
            c.ask(409)
        self.assertIn(CUES["pace"]["step"], str(c.sent[-1]))
        self.assertEqual(before, c.vault.list(c.owner, "study-citation"))
        self.f.app.state.bound_chats.grants.clear()
        self.assertTrue(c.chat_status()["remembered"])
        self.assertIn("fixture-quote", c.ask()["text"])
        self.assert_private(c.sent[-1])

    def skill(self):
        from unittest.mock import AsyncMock
        from chat_api import SkillChats, SkillRegistry
        import test_chat_api as chat

        c = self.prepare(courses.CourseCases())
        native = chat.NativeFixture()
        tutor = native.client("http://127.0.0.1:8001", "fixture-token")
        self.enterContext(patch("chat_api.fetch_socratic", AsyncMock(return_value=(chat.SOURCE, chat.NOTICE))))
        self.enterContext(patch("chat_api.SOCRATIC_BLOB", chat.git_blob(chat.SOURCE)))
        self.enterContext(patch("chat_api.LICENSE_BLOB", chat.git_blob(chat.NOTICE)))
        self.enterContext(patch("chat_api.DeepTutorClient", return_value=tutor))
        f = self.f
        registry = SkillRegistry(f.config.state_dir / "skills")
        chats = SkillChats(f.config.state_dir / "skill-chats")
        url = "/gateway/skill-chats/"
        started = f.client.post(url+"socratic", json={}, headers=f.headers)
        self.assertEqual(started.status_code, 200, started.text)
        return c, tutor, native, registry, chats, url, started.json()["chatId"]

    def test_skill_pause_during_setup_and_disable_during_dispatch(self):
        from contextlib import asynccontextmanager
        from chat_api import SKILL, WORKSPACE

        c, tutor, native, registry, chats, url, key = self.skill()
        f = self.f
        second = self.device()

        def send():
            return f.client.post(url+key+"/messages", headers=f.headers, json={"text":"Explain an example"})

        def change(action):
            return chats.change(c.owner, WORKSPACE, key, revision=chats.get(c.owner, WORKSPACE, key)["revision"],
                                action=action, skill_id=SKILL)

        original = tutor.ensure_starter

        async def pause(body):
            await original(body)
            change("pause")

        with patch.object(tutor, "ensure_starter", pause):
            self.assertEqual(send().status_code, 409)
        self.assertEqual(native.commands, [])
        change("resume")

        def enable(value):
            rev = registry.detail(c.owner, SKILL, workspace=WORKSPACE)["enablementRevision"]
            registry.set_enabled(c.owner, WORKSPACE, SKILL, value, expected_revision=rev)

        @asynccontextmanager
        async def interrupt(*args, **kwargs):
            async with native.connect(*args, **kwargs) as socket:
                enable(False)
                enable(True)
                yield socket

        with patch.object(tutor, "connector", interrupt):
            self.assertIn("skill changed", send().text)
        self.assertEqual(native.commands, [])
        # Teaching consent and explicit skills are independent. Changing
        # teaching guidance never injects a cue or detaches an approved skill.
        for action, payload in (
            ("save", dict(revision=2, subject="", name="", values=dict(pace="concise"))),
            ("enable", dict(enabled=False))
        ):
            self.assertEqual(second(action, accessRevision=1, **payload).status_code, 200)
            with patch.object(c.vault, "get", wraps=c.vault.get) as read:
                self.assertIn("Fixture", send().text)
                self.assertFalse(any(call.args[1] == KIND for call in read.call_args_list))
        self.assertEqual(len(native.commands), 2)
        self.assertEqual(native.commands[-1]["session_id"], native.session_id)
        self.assertEqual(len(native.messages), 4)
        self.assert_private(native.messages, native.commands, native.installed)

    def test_reopening_existing_skill_waits_for_another_devices_pause(self):
        from chat_api import WORKSPACE, SkillChats
        import httpx

        c, tutor, native, _, chats, url, key = self.skill()
        f = self.f
        session = native.session_id
        chats.bind_upstream_session(c.owner, WORKSPACE, key, session)
        saved = chats.get(c.owner, WORKSPACE, key)
        states = []

        async def run():
            origin = f.config.authority_origin
            admitted, queued = asyncio.Event(), asyncio.Event()
            original = SkillChats.list

            def listed(*args, **kwargs):
                rows = original(*args, **kwargs)
                queued.set()
                return rows

            async def project(row, bindings, _secret):
                states.append(bindings)
                admitted.set()
                await queued.wait()
                return session

            async with asyncio.timeout(6), httpx.AsyncClient(
                base_url=origin, transport=httpx.ASGITransport(app=f.app),
                cookies=dict(f.client.cookies), headers=f.headers
            ) as first, httpx.AsyncClient(base_url=origin, transport=httpx.ASGITransport(app=f.app)) as second:
                token, _ = f.app.state.gateway_sessions.issue(origin, "synthetic.native.session")
                second.cookies.set(f.config.session_cookie, token)
                csrf = (await second.get("/gateway/auth/csrf")).json()["csrfToken"]
                with patch.object(tutor, "open_native", project), patch.object(SkillChats, "list", listed):
                    pause = asyncio.create_task(first.post(url+key+"/binding",
                        json=dict(action="pause", revision=saved["revision"])))
                    await admitted.wait()
                    reopen = await second.post(url+"open-native", json=dict(start=True, nativeSessionId=session),
                                               headers={"Origin":origin,"X-CSRF-Token":csrf})
                    self.assertEqual((await pause).status_code, 200)
                    self.assertEqual(reopen.status_code, 200)
                    self.assertEqual(reopen.json()["chatId"], key)

        asyncio.run(run())
        self.assertEqual([row[0]["status"] for row in states], ["paused","paused"])
        self.assert_private(states)
        self.assertEqual(native.commands, [])
        self.assertEqual(len(chats.list(c.owner, WORKSPACE)), 1)

    def test_agents_respect_correction_and_opt_out_on_another_device(self):
        import httpx
        c = self.prepare(courses.CourseCases())
        c.course()
        second = self.device()
        original = self.f.service.transport

        async def manifest(request):
            if request.url.path == "/api/stages/stage-generated/manifest":
                return httpx.Response(200, json=dict(rev=1, scenes=[
                    dict(id=row["id"], rev=1, order=i) for i, row in enumerate(c.document["scenes"])]))
            return await original.handle_async_request(request)
        self.f.service.transport = httpx.MockTransport(manifest)
        original_scenes = str(c.document)
        stage = self.f.pointer("classroom", "stage", "stage-generated", None)

        def change():
            save = second("save", accessRevision=1, revision=2, subject="", name="", values=dict(pace="concise"))
            self.assertEqual(save.status_code, 200)
        c.after = change
        c.post("discuss", 409, **c.question)
        c.after = None
        response = c.post("discuss", **c.question)
        self.assertIn(CUES["pace"]["concise"], str(c.sent[-1]))
        self.assertNotIn(CUES["pace"]["step"], str(c.sent[-1]))
        self.assert_private(response.text)
        c.after = lambda: self.assertEqual(second("pause", accessRevision=1, paused=True, recipient=stage).status_code, 200)
        c.post("discuss", 409, **c.question)
        c.after = None
        for role in c.question["agents"]:
            reply = c.post("discuss", **dict(c.question, agents=[role]))
            self.assertIn(role, reply.text)
            self.assert_private(c.sent[-1], reply.text)
        self.assertEqual(original_scenes, str(c.document))
        self.assertTrue(self.post("inspect")["enabled"])

    def test_suggestion_rejected_on_peer_cannot_return_after_correction_and_reconnect(self):
        c = self.prepare(courses.CourseCases())
        peer = self.device()
        target = dict(recipient=c.stage, fingerprint="f"*64)

        def form(preview):
            return {k:preview[k] for k in ("accessRevision", "revision", "proof", "subject")}

        first = self.post("review", **target, watchChanges=True)
        other = peer("review", **target, watchChanges=True).json()
        self.assertNotEqual(first["proof"], other["proof"])
        self.assertEqual(peer("decline", **target, **form(first)).status_code, 409)
        self.assertEqual(peer("decline", **target, **form(other)).status_code, 200)
        late = dict(**form(first), field="pace", value="step")
        self.post("apply", 409, **target, **late)
        self.post("save", revision=3, accessRevision=1, subject="", name="", values=dict(pace="concise"))
        self.post("enable", enabled=False, accessRevision=1)
        paused = c.vault.list(c.owner, KIND)
        self.post("apply", 409, **target, **late)
        self.assertEqual(paused, c.vault.list(c.owner, KIND))
        self.post("enable", enabled=True, accessRevision=2)
        resumed = self.device()
        self.assertTrue(resumed("review", **target).json()["handled"])
        self.assertEqual(resumed("apply", **target, **late).status_code, 409)
        result = resumed("inspect").json()
        self.assertEqual(result["general"], {"pace":"concise"})
        self.assertEqual([r["action"] for r in result["history"]].count("decline"), 1)
        self.assertNotIn(target["fingerprint"], str(c.vault.list(c.owner, KIND)))
        self.assertFalse(c.sent)

    def test_opt_out_preserves_existing_citation_exports_and_reads_no_profile(self):
        import test_study_citations
        c = self.prepare(test_study_citations.CitationLesson())
        stage = c.create()
        one, two, _ = c.document["scenes"]
        printed = c.copy("/print", target=dict(recipient=stage))
        bundle = c.bundle(stage, [one, two])
        peer = self.device()
        for action, args in (
            ("save", dict(revision=2, subject="", name="", values=dict(pace="concise"))),
            ("enable", dict(enabled=False))
        ):
            self.assertEqual(peer(action, accessRevision=1, **args).status_code, 200)
            records = c.vault.list(c.owner, KIND)
            with patch.object(c.vault, "get", wraps=c.vault.get) as read:
                self.assertEqual(c.copy("/print", target=dict(recipient=stage)), printed)
                self.assertEqual(c.bundle(stage, [one, two]), bundle)
                self.assertFalse(any(call.args[1] == KIND for call in read.call_args_list))
            self.assertEqual(c.vault.list(c.owner, KIND), records)
            self.assert_private(bundle, printed, c.document)

    def test_two_devices_edit_one_revision_only_once(self):
        c = self.prepare(courses.CourseCases())
        second = self.device()
        initial = self.post("inspect", watchChanges=True)
        other = second("inspect", watchChanges=True).json()
        self.assertNotEqual(initial["changeId"], other["changeId"])
        self.assertNotEqual(initial["viewId"], other["viewId"])
        with patch.object(c.vault, "get", wraps=c.vault.get) as read:
            self.assertEqual(self.post("changes"), {"changeId":initial["changeId"]})
            check = second("changes")
            self.assertEqual(check.json(), {"changeId":other["changeId"]})
            self.assertIn("no-store", check.headers["Cache-Control"])
            self.assertFalse(any(call.args[1] == KIND for call in read.call_args_list))
        self.post("changes", 400, subject=self.key)
        payload = dict(accessRevision=1, revision=2, name="", subject="")
        self.post("save", 409, **payload, viewId=other["viewId"], values={})
        barrier = Barrier(2, timeout=5)

        def save(view, pace):
            body = {**payload, "viewId":view["viewId"], "values":{"pace":pace}}
            barrier.wait()
            if view is other:
                return second("save", **body)
            return self.f.client.post("/gateway/study-context/teaching/save", headers=self.f.headers, json=body)

        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(save, [initial, other], ["step", "concise"]))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        result = self.post("inspect", watchChanges=True)
        self.assertEqual(result["revision"], 3)
        self.assertEqual(result["general"], next(r.json()["general"] for r in responses if r.status_code == 200))
        self.assertNotEqual(result["changeId"], initial["changeId"])
        self.assertNotEqual(second("changes").json()["changeId"], other["changeId"])
        self.assertEqual(result["subjects"], initial["subjects"])

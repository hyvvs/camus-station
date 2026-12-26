"""Job grants are current on both sides of native work. No model or real data."""
import hashlib
import json
import unittest

import httpx
import test_material_selection as fixture


class DocumentJobs(unittest.TestCase):
    native = fixture.MaterialSelectionTests.native
    native_material = fixture.MaterialSelectionTests.native_material
    pointer = fixture.MaterialSelectionTests.pointer
    select = fixture.MaterialSelectionTests.select
    capture = fixture.MaterialSelectionTests.capture
    record = fixture.MaterialSelectionTests.record

    def setUp(self):
        fixture.MaterialSelectionTests.setUp(self)
        self.service.transport = httpx.MockTransport(self.handle)
        self.downloads, self.jobs = [], []
        self.after = None
        self.content = b'x'*52
        self.response = httpx.Response(200, json=dict(state="partial", text="fixture-quote"))

    def handle(self, request):
        path = request.url.path
        if path.startswith('/internal/camus/documents/'):
            self.assertEqual(request.url.host, 'tutor')
            self.assertEqual(request.headers["authorization"], "Bearer synthetic.native.session")
            self.assertTrue(request.headers.get('x-gateway-internal-secret'))
            self.assertFalse(request.url.query)
            self.jobs.append((path, request.content))
            if self.after:
                self.after()
            return self.response
        self.assertNotIn('x-gateway-internal-secret', request.headers)
        if path.endswith(('/download','/original')):
            self.downloads.append((path, dict(request.url.params)))
            return httpx.Response(200, content=self.content)
        return self.native_material(request)

    def save(self, *rows, mode="selected"):
        saved = self.select(rows, mode).json()
        source = self.capture(saved).json()["sources"]
        self.body = dict(revision=saved["revision"], context=self.context, selection=saved["materials"]["selection"],
                         document=dict(sourceId=source[0]["sourceId"] if source else '0'*64,
                                       versionId=source[0]["versionId"] if source else '0'*64,options={}))
        self.before = self.record()

    def post(self, action="status", *, headers=None, status=200, **options):
        self.body['document']['options'] = options
        result = self.client.post("/gateway/study-context/materials/documents/"+action,
                                  json=self.body, headers=self.headers if headers is None else headers)
        self.assertEqual(result.status_code, status, result.text)
        if status != 200:
            self.assertNotIn('fixture-quote', result.text)
            self.assertNotIn('synthetic-private', result.text)
        else:
            self.assertIn('no-store', result.headers['cache-control'])
        return result

    def test_lesson_handshake_is_bounded_and_rechecks_stage_and_grant(self):
        base = "/gateway/study-context/materials/library/"
        before = self.record()
        fetched, committed = [], []
        fault = ""
        rev = 4

        def handle(request):
            nonlocal rev
            path = request.url.path
            if path.startswith("/api/stages/"):
                self.assertNotIn("x-gateway-internal-secret", request.headers)
                self.assertNotEqual(request.headers["authorization"], "Bearer synthetic.native.session")
                if path.endswith("/manifest"):
                    if fault == "unshared" and fetched:
                        return httpx.Response(403)
                    if fault == "revoked" and committed:
                        return httpx.Response(403)
                    return httpx.Response(200, json=dict(rev=rev, scenes=[
                        dict(id="second", order=1, rev=3), dict(id="first", order=0, rev=2)]))
                self.assertEqual(path, "/api/stages/test/scenes")
                fetched.append(request.url.params["ids"])
                if fault == "edit":
                    rev += 1
                return httpx.Response(200, json=dict(scenes=[dict(id="second",
                    stageId="other" if fault=="foreign" else "test", title="Light",
                    content=dict(type="quiz", questions=[dict(question="Prism",answer="hidden")]))]))
            if path.startswith("/internal/camus/documents/"):
                self.assertTrue(request.headers.get("x-gateway-internal-secret"))
                self.assertEqual(request.headers["authorization"], "Bearer synthetic.native.session")
                payload=json.loads(request.content)
                self.assertEqual(payload["ids"], ["first", "second"])
                if "scenes" not in payload:
                    return httpx.Response(200,json=dict(requestUnits=[3 if fault=="invalid" else 2]))
                committed.extend(payload["scenes"])
                return httpx.Response(200,json=dict(state="partial", text="fixture-quote"))
            return self.handle(request)

        self.service.transport=httpx.MockTransport(handle)
        pointer=self.pointer("classroom","stage","test",None)
        body=dict(revision=self.revision,context=self.context,selection=dict(mode="selected",references=[pointer]))
        response=self.client.post(base+"capture", json=body,headers=self.headers)
        self.assertEqual(response.status_code,200,response.text)
        row=response.json()["sources"][0]
        body["document"]=dict(sourceId=row["sourceId"],versionId=row["versionId"],options={"cursor":0})
        for fault, status in [("",200),("invalid",409),("foreign",409),("unshared",403),("revoked",403),("edit",409)]:
            fetched.clear()
            committed.clear()
            result=self.client.post(base+"documents/step",json=body,headers=self.headers)
            self.assertEqual(result.status_code,status,result.text)
            self.assertEqual(fetched, [] if fault=="invalid" else ["second"])
            self.assertEqual(committed,[dict(id="second",heading="Light",body="Prism")]
                             if fault in ("","revoked") else [])
            if status!=200:
                self.assertNotIn("fixture-quote",result.text)
        self.assertEqual(self.record(),before)

    def test_large_scene_slices_preserve_order_and_drop_unrelated_content(self):
        import asyncio
        from fastapi import HTTPException
        from lesson_source import fetch_units
        requested=[]
        def handle(request):
            ids=request.url.params["ids"].split(",")
            requested.append(ids)
            if len(ids)>1:
                return httpx.Response(200, content=b" "*(4*1024**2+1))
            actions=[dict(type="speech",text="Narration"),dict(type="wb_draw_text",content="<b>Draw</b>"),
                     dict(type="wb_draw_latex",latex="a+b"),dict(type="wb_draw_table",data=[["c","d"]]),
                     dict(type="wb_draw_code",code="x = 2"),dict(type="widget_set_state",value="hidden")]
            return httpx.Response(200,json=dict(scenes=[dict(id=ids[0],stageId="s",content=dict(type="slide"),
                                                            actions=actions)]))
        async def run():
            async with httpx.AsyncClient(base_url="http://classroom",transport=httpx.MockTransport(handle)) as client:
                rows=await fetch_units(client,"s",["one","two","three"],[3,1])
                self.assertEqual([x["id"] for x in rows],["three","one"])
                self.assertEqual(rows[1]["body"],"Narration\nDraw\na+b\nc\td\nx = 2")
                with self.assertRaises(HTTPException):
                    await fetch_units(client,"s",["one"],[1,1])
        asyncio.run(run())
        self.assertEqual(requested,[["three","one"],["three"],["one"]])

    def test_lesson_split_preserves_denials_and_total_budget(self):
        import asyncio
        from fastapi import HTTPException
        from lesson_source import fetch_units

        async def run(fault, status, expected):
            requests = []

            def handle(request):
                ids = request.url.params["ids"].split(",")
                requests.append(ids)
                if fault == "initial":
                    return httpx.Response(403)
                if len(ids) > 1 or fault == "single":
                    return httpx.Response(200, content=b" " * (4*1024**2+1))
                if fault == "second" and ids == ["b"]:
                    return httpx.Response(404)
                scene = dict(id=ids[0], stageId="s", content=dict(type="slide"),
                             actions=[dict(type="speech", text="x" * (2*1024**2+1))])
                return httpx.Response(200, json=dict(scenes=[scene]))

            async with httpx.AsyncClient(base_url="http://classroom", transport=httpx.MockTransport(handle)) as client:
                with self.assertRaises(HTTPException) as error:
                    await fetch_units(client, "s", ["a","b"], [1,2])
            self.assertEqual(error.exception.status_code, status)
            self.assertEqual(requests, expected)

        asyncio.run(run("initial", 403, [["a","b"]]))
        asyncio.run(run("single", 413, [["a","b"],["a"]]))
        asyncio.run(run("second", 404, [["a","b"],["a"],["b"]]))
        asyncio.run(run("combined", 413, [["a","b"],["a"],["b"]]))

    def test_safe_lesson_fields(self):
        from lesson_source import project
        slide = {"id":"scene1","title":"Optics","notes":"private notes",
                 "actions":[{"type":"speech","text":"Spoken text"},{"type":"code","text":"private"}],
                 "content":{"type":"slide","canvas":{"elements":[
                     {"type":"text","content":"<p>Lens &amp; prism</p><script>private</script>"
                      "<div hidden>private</div><span style='display: none'>private</span>"},
                     {"type":"shape","text":{"content":"<b>Diagram</b>"}},
                     {"type":"text","hidden":True,"content":"private"},
                     {"type":"table","data":[[{"text":"A"},{"text":"B"}]]},
                     {"type":"image","caption":"Figure 1","src":"private"},
                     {"type":"latex","latex":"E=mc^2"}]}}}
        self.assertEqual(project(slide)["body"],"Lens & prism\nDiagram\nA\tB\nFigure 1\nE=mc^2\nSpoken text")
        quiz = {"id":"q", "content":{"type":"quiz","questions":[
            {"question":"Prompt","answer":"hidden","analysis":"hidden","explanation":"hidden"}]}}
        self.assertEqual(project(quiz)["body"],"Prompt")
        self.assertFalse(project({"id":"i","content":{"type":"interactive","html":"private"}})["body"])

    def test_cache_control_requires_a_library_intent(self):
        self.save(self.pointer())
        self.post("clear-cache", cacheToken="a"*64, status=404)
        self.assertFalse(self.jobs)

    def test_scoped_prepare_carries_only_original(self):
        self.content=b'p'*42
        self.save(self.pointer(scope="study"))
        self.post("prepare")
        self.assertEqual(self.downloads, [("/files/library/file-1/download", {"dt_workspace":"study"})])
        self.assertEqual(self.jobs, [("/internal/camus/documents/prepare", self.content)])
        self.assertEqual(self.record(),self.before)

    def test_no_unsigned_selection_and_no_user_supplied_path(self):
        self.save(self.pointer())
        self.post(headers={}, status=403)
        self.post("prepare", path="/other",status=400)
        self.post("unknown",status=404)
        self.post("search",sha256="f"*64,query="private",status=409)
        self.body["document"]["versionId"]="0"*64
        self.post(status=409)
        self.assertFalse(self.downloads or self.jobs)

    def test_explicit_none_and_inherit_are_not_search_grants(self):
        self.save(mode="none")
        self.post(status=409)
        self.assertFalse(self.downloads or self.jobs)
        self.revision=self.body["revision"]
        self.save(mode="inherit")
        self.post(status=409)
        self.assertFalse(self.downloads or self.jobs)

    def test_source_removed_during_download_cannot_finish_import_or_start_embeddings(self):
        self.save(self.pointer("classroom", "material", "material-1", "session-1"))
        sha = hashlib.sha256(self.content).hexdigest()

        def during_read(request):
            result = self.handle(request)
            if request.url.path.endswith("/original"):
                self.denied["/api/materials/material-1"] = 404
            return result

        self.service.transport = httpx.MockTransport(during_read)
        self.post("prepare", status=404)
        self.denied.clear()
        self.post("vectors", sha256=sha, profile="c"*64, nextPassage=12, status=404)
        self.assertEqual(len(self.downloads), 2)
        self.assertFalse(self.jobs)
        self.assertEqual(self.record(), self.before)

    def test_long_read_stops_before_spooling_rest_of_withdrawn_source(self):
        import asyncio
        from fastapi import HTTPException
        from document_jobs import authorized_bytes

        class Original:
            chunks = 0

            async def aiter_bytes(self, size):
                for _ in range(160):
                    self.chunks += 1
                    yield b"x" * size

        async def withdraw():
            raise HTTPException(403)

        async def exercise():
            source = Original()
            released = 0
            with self.assertRaises(HTTPException) as error:
                async for chunk in authorized_bytes(source, 20 * 1024**2, withdraw):
                    released += len(chunk)
            self.assertEqual(error.exception.status_code, 403)
            self.assertLessEqual(source.chunks, 64)
            self.assertLess(released, 8 * 1024**2)

        asyncio.run(exercise())

    def test_revoked_after_search_withholds_text(self):
        self.save(self.pointer())
        self.after=lambda:setattr(self,"deleted",True)
        self.post("search", sha256="a"*64, query="evidence",status=404)
        self.assertEqual(len(self.jobs),1)
        self.assertEqual(self.record(),self.before)


    def test_semantic_grant_is_checked_before_and_after_private_work(self):
        self.save(self.pointer())
        args=dict(sha256="a"*64,first=5,last=8)
        self.post("semantic-info",headers={},status=403,**args)
        self.assertFalse(self.jobs)
        self.post("semantic-info",**args)
        self.post("vectors",profile="c"*64,nextPassage=12,**args)
        self.after=lambda:setattr(self,"deleted",True)
        self.post("semantic",profile="c"*64,query="evidence",status=404,**args)
        self.assertEqual(len(self.jobs),3)
        self.assertEqual(self.record(),self.before)

    def test_semantic_failures_never_forward_provider_errors(self):
        self.save(self.pointer())
        for status in (412,424,502):
            self.response=httpx.Response(status,json=dict(detail="synthetic-private"))
            self.post("semantic",sha256="a"*64,profile="b"*64,query="evidence",status=status)
        self.assertEqual(self.record(),self.before)

    def test_old_context_or_expired_session_withholds_result(self):
        self.save(self.pointer())
        self.after=lambda:self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
        self.post(status=401)
        self.assertEqual(len(self.jobs),1)

    def test_classroom_content_must_match_even_when_metadata_is_identical(self):
        self.save(self.pointer("classroom","material","material-1","session-1"))
        sha=hashlib.sha256(self.content).hexdigest()
        self.post("search",sha256=sha,query="private")
        self.assertEqual(json.loads(self.jobs[0][1]),dict(sha256=sha,query="private"))
        self.content=b'y'*52
        self.post("search",sha256=sha,query="private",status=409)
        self.assertEqual(len(self.jobs),1)
        self.assertEqual(self.downloads,[('/api/materials/material-1/original',{"sessionId":"session-1"})]*2)

    def test_verification_checks_tutor_original_and_never_relays_errors(self):
        self.save(self.pointer())
        self.content=b"z"*42
        self.post("verify",sha256="a"*64,status=409)
        self.assertFalse(self.jobs)
        self.response=httpx.Response(507,json=dict(detail="synthetic-private"))
        self.post("step",cursor=0,sha256="a"*64,status=507)

    def test_preview_opens_one_library_source_without_changing_chat(self):
        self.save(self.pointer(scope="study"))
        body=dict(revision=self.body["revision"],context=self.context,
                  selection={"mode":"selected","references":[self.pointer()]})
        base="/gateway/study-context/materials/library/"
        captured=self.client.post(base+"capture", json=body,headers=self.headers)
        self.assertEqual(captured.status_code,200,captured.text)
        row=captured.json()["sources"][0]
        self.assertNotEqual(row["sourceId"],self.body["document"]["sourceId"])
        body["document"]=dict(sourceId=row["sourceId"],versionId=row["versionId"],options={})
        self.assertEqual(self.client.post(base+"documents/status",json=body,headers=self.headers).status_code,200)
        self.assertEqual(self.client.post(base.replace("library/","")+"documents/status",
                                         json=body,headers=self.headers).status_code,409)
        self.assertEqual(self.record(),self.before)
        self.deleted=True
        denied=self.client.post(base+"documents/status",json=body,headers=self.headers)
        self.assertEqual(denied.status_code,404)
        self.assertNotIn("fixture-quote",denied.text)
        self.assertEqual(len(self.jobs),1)

    def test_preview_cannot_broaden_to_a_chat_or_other_workspace(self):
        self.save(self.pointer())
        base="/gateway/study-context/materials/library/capture"
        for scope, refs in [(self.context, [self.pointer(scope="study")]),
                            (self.context, [self.pointer(),self.pointer(scope="study")]),
                            (self.pointer('tutor','conversation','abc',''),[self.pointer()])]:
            body=dict(revision=self.body["revision"],context=scope,selection=dict(mode="selected",references=refs))
            self.assertEqual(self.client.post(base,json=body,headers=self.headers).status_code,400)
        self.assertEqual(self.record(),self.before)

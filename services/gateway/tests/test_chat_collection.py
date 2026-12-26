"""Cross-engine collection, isolated native chat, one reviewed model and no fallback."""
import json
import unittest

import httpx
import test_source_comparison as pairs
import test_source_turn as fixtures


class CollectionTests(unittest.TestCase):
    ask = fixtures.StudyGeneration.ask

    def setUp(self):
        fixtures.StudyGeneration.setUp(self)
        pairs.Comparison.pair(self, True)
        f = self.fixture
        self.handle = None
        self.empty = False
        previous = f.service.transport
        self.answer = {"matches":[{"index":1,"excerpt":"fixture-two"},{"index":0,"excerpt":"quote"}]}
        doc = self.body["document"]
        del doc["question"]
        doc.update(mode="sources-only",remember=True)
        for i,item in enumerate(doc["items"]):
            item.pop("citation")
            item.update(name=f"Book {i+1}")

        async def service(req):
            path = req.url.path
            if path=="/internal/camus/source-chat":
                value = json.loads(req.content)
                self.assertEqual(value["session"],"chat-1")
                if "handle" in value:
                    self.assertEqual(value["expected"],self.handle)
                    self.handle = value["handle"]
                return httpx.Response(200,json={"handle":self.handle})
            if path.endswith(("/documents/status","/documents/search")):
                args=json.loads(req.content)
                sha=args["sha256"]
                hit=self.hit if sha==self.sha else self.right
                hits=[] if self.empty else [dict(hit,first=11,last=12)]
                return httpx.Response(200,json=dict(sha256=sha,total=19,searchable=18,hits=hits,
                    coverage=dict(first=11,last=12,searchable=1 if sha==self.sha else 2)))
            return await previous.handle_async_request(req)
        f.service.transport = httpx.MockTransport(service)

    def provider_response(self,req):
        body=json.loads(req.content)
        self.assertEqual(set(body),{"messages","model","stream"})
        system,user=body["messages"]
        self.assertEqual(json.loads(user["content"]),dict(question=self.opts["question"],
            passages=[dict(index=0,text="fixture-quote"),dict(index=1,text="fixture-two")]))
        self.sent.append(True)
        if self.after:
            self.after()
        msg=dict(role="assistant",content=json.dumps(self.answer))
        return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

    def submit(self,key=None,status=200,**changes):
        f=self.fixture
        doc=dict(self.body["document"],**changes)
        if key:
            doc["scope"]=key
        res=f.client.post("/gateway/study-context/materials/library/collection/"+("bind" if key else "review"),
            json=dict(self.body,document=doc),headers=f.headers)
        self.assertEqual(res.status_code,status,res.text)
        return res.json()

    def control(self,action="status",**values):
        f=self.fixture
        doc=dict(recipient=self.body["document"]["recipient"],**values)
        res=f.client.post("/gateway/study-context/materials/chat/"+action,json=doc,headers=f.headers)
        self.assertEqual(res.status_code,200,res.text)
        return res.json()

    def test_long_range_reaches_last_chapter_and_checks_every_claim(self):
        f = self.fixture
        old = f.service.transport
        pages = [2, 195, 392, 614, 750, 1054, 1273, 1499]
        hits = [dict(self.hit, first=1, last=1500, page=p, quote=f"Chapter {p}", citationId=f"{p:064x}") for p in pages]
        checked = []
        changed = False

        async def original(req):
            nonlocal changed
            if "/documents/" in req.url.path:
                options = json.loads(req.content)
                sha = options["sha256"]
                if req.url.path.endswith("/verify"):
                    page = options["page"]
                    hit = hits[pages.index(page)]
                    checked.append(page)
                    return httpx.Response(200,json=dict(sha256=sha,total=1500,citation=hit,
                        text="edited" if changed and page==1499 else hit["quote"]))
                if req.url.path.endswith("/search"):
                    self.assertEqual((options["first"],options["last"]),(1,1500))
                return httpx.Response(200,json=dict(sha256=sha,total=1500,searchable=1500,
                    hits=hits,coverage=dict(first=1,last=1500,searchable=1500)))
            return await old.handle_async_request(req)

        def provider(req):
            nonlocal changed
            body=json.loads(req.content)
            data=json.loads(body["messages"][1]["content"])
            self.assertEqual(data["passages"],[dict(index=i,text=h["quote"]) for i,h in enumerate(hits)])
            self.assertTrue(set(pages).issubset(checked))
            checked.clear()
            changed=bool(self.sent)
            self.sent.append(True)
            answer=dict(matches=[dict(index=i,excerpt=hits[i]["quote"]) for i in [0,4,7]])
            message=dict(role="assistant",content=json.dumps(answer))
            return httpx.Response(200,json=dict(choices=[dict(message=message,finish_reason="stop")]))

        f.service.transport = httpx.MockTransport(original)
        f.app.state.provider_bridge.transport = httpx.MockTransport(provider)
        self.body["selection"]["references"].pop()
        self.body["document"]["items"].pop()
        self.body["document"]["items"][0].update(first=1,last=1500)
        self.submit(self.submit()["scope"])
        reply = self.ask()["text"]
        for page in [2,750,1499]:
            self.assertIn(f"unit {page} ",reply)
        self.assertIn("1500 of 1500",reply)
        self.assertTrue(set(pages).issubset(checked))
        self.ask(409)

    def test_summary_is_scoped_rechecked_and_does_not_invent_prose(self):
        f = self.fixture
        old = f.service.transport
        fault = ""
        async def original(req):
            if not req.url.path.endswith("/overview"):
                return await old.handle_async_request(req)
            args = json.loads(req.content)
            self.assertEqual((args["first"],args["last"]), (11,12))
            sha = args["sha256"]
            left = sha==self.sha
            hit = self.hit if left else self.right
            section = dict(first=10 if fault=="outside" else 11,last=12,review=not left)
            return httpx.Response(200,json=dict(sha256=sha,total=19,retrieval="section-extracts",
                coverage=dict(first=11,last=12,searchable=1 if left else 2,sampled=3 if fault=="sample" else 1),
                hits=[dict(hit,first=11,last=12,section=section,heading="private heading")]))

        def provider(req):
            system, user = json.loads(req.content)["messages"]
            self.assertIn("section summary",system["content"])
            self.assertEqual(json.loads(user["content"])["passages"],
                [dict(index=i,text=h["quote"],source=i+1,unit=h["page"]) for i,h in enumerate([self.hit,self.right])])
            self.sent.append(True)
            self.changed = fault=="replace"
            answer = dict(matches=[dict(index=0,excerpt="quote")])
            if fault=="prose":
                answer["summary"]="The chapter proved this."
            if fault=="unsupported":
                answer={"unsupported":True}
            message = dict(role="assistant",content=json.dumps(answer))
            return httpx.Response(200,json=dict(choices=[dict(message=message,finish_reason="stop")]))

        f.service.transport = httpx.MockTransport(original)
        self.submit(self.submit()["scope"])
        self.opts["question"]='"summary"'
        self.assertNotIn("Section summaries", self.ask()["text"])  # exact lookup
        self.sent.clear()
        f.app.state.provider_bridge.transport = httpx.MockTransport(provider)
        self.opts["question"]="What is the main argument of this book?"
        for fault in ("outside","sample"):
            self.ask(409)
        self.assertFalse(self.sent)
        fault = ""
        reply = self.ask()["text"]
        self.assertIn("Section summaries",reply)
        self.assertIn("Also check this passage",reply)
        self.assertIn("1 of 2 units indexed",reply)
        self.assertIn("fixture-quote",reply)
        self.assertEqual(reply.count("#camus-source-"),2)
        self.assertNotIn("Possible disagreement",reply)
        self.assertNotIn("private heading",reply)
        fault = "unsupported"
        self.assertNotIn("#camus-source-",self.ask()["text"])
        fault = "prose"
        self.ask(422)
        fault = "replace"
        self.ask(409)
        self.assertEqual(len(self.sent),4)

    def test_compare_two_books_preserves_omitted_counterexample_and_reports_missing_source(self):
        f = self.fixture
        self.hit["quote"] = "Seedling survival improved with drip irrigation."
        self.right["quote"] = "Fewer saplings survived where water arrived by drip."
        old = f.service.transport
        missing, seen = False, []

        async def original(req):
            if not req.url.path.endswith("/overview"):
                return await old.handle_async_request(req)
            args = json.loads(req.content)
            self.assertEqual(args["query"], self.opts["question"])
            left = args["sha256"] == self.sha
            seen.append(left)
            hit = self.hit if left else self.right
            section = dict(first=11,last=12,review=False)
            hits = [dict(hit,first=11,last=12,section=section)] if left or not missing else []
            return httpx.Response(200,json=dict(sha256=args["sha256"],total=19,
                retrieval="section-extracts",coverage=dict(first=11,last=12,searchable=2,sampled=1),
                hits=hits))

        def provider(req):
            system,user = json.loads(req.content)["messages"]
            passages = json.loads(user["content"])["passages"]
            self.assertEqual([p["source"] for p in passages], [1] if missing else [1,2])
            self.assertEqual("0 and 1" in system["content"], not missing)
            data = dict(matches=[dict(index=0,excerpt="improved")])
            msg = dict(role="assistant",content=json.dumps(data))
            return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

        f.service.transport = httpx.MockTransport(original)
        f.app.state.provider_bridge.transport = httpx.MockTransport(provider)
        self.submit(self.submit()["scope"])
        self.opts["question"] = "Compare seedling survival"
        reply = self.ask()["text"]
        self.assertIn("Check excerpts 1 and 2",reply)
        self.assertIn("Fewer saplings survived",reply)
        self.assertEqual(reply.count("#camus-source-"),2)
        self.assertNotIn("Possible disagreement", reply)
        import re
        keys = re.findall(r"#camus-source-([a-f0-9]{64})",reply)
        for key,hit,item in zip(keys,[self.hit,self.right],self.body["document"]["items"],strict=True):
            result = f.client.post("/gateway/study-context/materials/citation",
                json=dict(recipient=self.body["document"]["recipient"],key=key),headers=f.headers)
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()["edition"],item["sha256"])
            self.assertEqual(result.json()["excerpt"],hit["quote"])
        self.opts["question"] = "Explain seedling survival across both books"
        reply = self.ask()["text"]
        self.assertIn("Supporting passages",reply)
        self.assertIn("Check excerpts 1 and 2",reply)
        self.assertEqual(reply.count("#camus-source-"),2)
        missing = True
        self.opts["question"] = "Do the authors agree on survival in Chapter 2?"
        reply = self.ask()["text"]
        self.assertIn("Incomplete comparison",reply)
        self.assertEqual(reply.count("#camus-source-"),1)
        self.assertNotIn("Fewer saplings",reply)
        self.opts["question"] = "Explain seedling survival across both books"
        reply = self.ask()["text"]
        self.assertIn("only one supporting passage",reply)
        self.assertIn("Incomplete comparison",reply)
        self.assertEqual(seen,[True,False]*4)

    def test_explanation_keeps_both_endpoints_and_rechecks_direction(self):
        f = self.fixture
        old = f.service.transport
        base = dict(self.hit, page=11,quote="Prisms separate colors. See Section 2.")
        other = dict(self.hit, page=12,quote="For example, red bends less.",citationId="a"*64)
        stage = "valid"
        def row(hit):
            return dict(hit,first=11,last=12)
        async def original(req):
            nonlocal stage
            if req.url.path.endswith("/overview"):
                left = json.loads(req.content)["sha256"] == self.sha
                data = [dict(row(h),section=dict(first=h["page"],last=h["page"],review=False))
                        for h in (base,other)] if left else []
                if left:
                    data[1]["connection"] = dict(kind="reference",anchor=base["citationId"] if stage!="orphan" else "e"*64)
                return httpx.Response(200,json=dict(sha256=json.loads(req.content)["sha256"],total=19,
                    retrieval="section-extracts",coverage=dict(first=11,last=12,searchable=2,sampled=2),hits=data))
            if req.url.path.endswith("/verify"):
                args = json.loads(req.content)
                h = base if args["page"] == 11 else other
                self.assertNotIn("connection",args)
                return httpx.Response(200,json=dict(sha256=self.sha,total=19,page=h["page"],text=h["quote"],
                    citation=row(h),reading=[dict(kind="heading",page=12,label="Section 2")] if stage=="valid" else []))
            return await old.handle_async_request(req)
        def provider(req):
            nonlocal stage
            system,user = json.loads(req.content)["messages"]
            self.assertIn("0 to 1 (reference)",system["content"])
            self.assertNotIn(base["citationId"],user["content"])
            self.assertNotIn("Prisms",system["content"])
            self.sent.append(True)
            if len(self.sent)==2:
                stage = "redirect"
            obj = dict(matches=[dict(index=0,excerpt="Prisms")])
            msg = dict(role="assistant",content=json.dumps(obj))
            return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))
        f.service.transport = httpx.MockTransport(original)
        f.app.state.provider_bridge.transport = httpx.MockTransport(provider)
        self.submit(self.submit()["scope"])
        self.opts["question"] = "Explain prisms"
        for stage in ("orphan","redirect"):
            self.ask(409)
        self.assertFalse(self.sent)
        stage = "valid"
        reply = self.ask()["text"]
        self.assertIn("Excerpt 1 points to the section quoted in excerpt 2",reply)
        self.assertIn("possible example",reply)
        self.assertIn(other["quote"][:-1],reply)
        self.assertEqual(reply.count("#camus-source-"),2)
        self.ask(409)
        self.assertEqual(len(self.sent),2)

    def test_registry_revoked_while_checking_last_passage_stops_before_provider(self):
        from test_knowledge_document import register_second_source
        registry = register_second_source(self)
        self.submit(self.submit()["scope"])
        f = self.fixture
        old = f.service.transport
        checked = []

        async def original(req):
            response = await old.handle_async_request(req)
            if req.url.path.endswith("/verify"):
                checked.append(True)
                if len(checked)==2:
                    registry.clear()
            return response

        f.service.transport = httpx.MockTransport(original)
        self.ask(404)
        self.assertEqual(len(checked),2)
        self.assertFalse(self.sent)

    def test_summary_budget_keeps_two_positions_in_one_long_chapter(self):
        from chat_collection import section_group, evidence_budget
        hits = [dict(self.hit, first=1,last=1,page=1,start=n,
                     section=dict(first=1,last=1,review=n==500000)) for n in [0,500000,120]]
        group = section_group(dict(retrieval="section-extracts",hits=hits),1,1)
        matches = evidence_budget([group]*8)
        self.assertEqual(len(matches),16)
        for i in range(8):
            self.assertEqual([x["hit"]["start"] for x in matches if x["source"]==i],[0,500000])
        self.assertTrue(all("section" not in m["hit"] for m in matches))

    def test_budget_is_fair_and_keeps_distant_chapters(self):
        from chat_collection import distributed, evidence_budget
        hits = [dict(self.hit, first=1,last=1500,page=p) for p in [2,21,30,31,40,748,810,1499]]
        group = distributed(hits,1,1500)
        self.assertEqual([x["page"] for x in group[:3]],[2,1499,748])
        selected=evidence_budget([group]*8)
        self.assertEqual(len(selected),16)
        for i in range(8):
            self.assertEqual([x["hit"]["page"] for x in selected if x["source"]==i],[2,1499])

    def test_registered_source_must_still_exist_after_chat_reopens(self):
        from test_knowledge_document import register_second_source
        registry = register_second_source(self)
        self.submit(self.submit()["scope"])
        self.assertIn("fixture-two",self.ask()["text"])
        self.fixture.app.state.bound_chats.grants.clear()
        registry.clear()
        self.assertFalse(self.control()["remembered"])
        self.ask(409)
        self.assertEqual(len(self.sent),1)

    def test_collection_survives_restart_only_by_choice(self):
        key=self.submit()["scope"]
        self.submit(key,409,remember=False)
        self.submit(key,409,mode="allow-outside")
        self.submit(key)
        self.submit(key,409)
        self.assertFalse(self.sent)
        self.ask(409,session="other")
        self.ask(400,memory=True)
        result=self.ask()["text"]
        self.assertIn("fixture-two",result)
        self.assertIn("Source 2",result)
        self.assertIn("Source 1",result)
        self.assertIn("Only indexed text",result)
        self.assertNotIn("secret",result)
        self.assertNotIn("fixture-two",str(self.vault.list(self.owner,"study-permission")))
        self.fixture.app.state.bound_chats.grants.clear()
        status=self.control()
        self.assertTrue(status["remembered"])
        self.assertEqual(len(status["collection"]),2)
        self.assertEqual(self.ask()["text"],result)
        prior=self.handle
        self.assertFalse(self.control("disconnect",revision=status["revision"])["bound"])
        self.ask(409,handle=prior)
        self.assertFalse(self.vault.list(self.owner,"study-permission"))
        self.assertEqual(self.original,self.fixture.record())
        self.submit(self.submit(remember=False)["scope"],remember=False)
        self.fixture.app.state.bound_chats.grants.clear()
        self.assertIsNone(self.control()["mode"])
        self.ask(409)

    def test_collection_rejects_mixed_quotes_and_checks_origins_after_send(self):
        self.submit(self.submit()["scope"])
        self.empty=True
        self.assertIn("No matching",self.ask()["text"])
        self.assertFalse(self.sent)
        self.empty=False
        for bad in ({"matches":[{"index":0,"excerpt":"fixture-two"}]},
                    {"matches":[{"index":True,"excerpt":"fixture-two"}]},
                    dict(self.answer,extra="not allowed")):
            good=self.answer
            self.answer=bad
            self.ask(422)
            self.answer=good
        self.after=lambda:setattr(self,"changed",True)
        self.ask(409)
        self.ask(409)
        self.assertEqual(len(self.sent),4)

    def test_eight_distinct_originals_same_bytes_and_no_scope_expansion(self):
        f = self.fixture
        old = f.service.transport
        refs = self.body["selection"]["references"]
        items = self.body["document"]["items"]
        missing = set()

        async def original(req):
            path = req.url.path
            if path.startswith("/files/library/extra-"):
                ident = path.rsplit("/", 1)[1]
                if ident in missing:
                    return httpx.Response(403)
                return httpx.Response(200, json=dict(id=ident, is_deleted=False,
                    sha256=items[1]["sha256"], size_bytes=42, mime_type="application/pdf"))
            return await old.handle_async_request(req)
        f.service.transport = httpx.MockTransport(original)
        for i in range(3,10):
            pointer = f.pointer("tutor","file",f"extra-{i}","study")
            res = f.client.post("/gateway/study-context/materials/library/capture",
                json=dict(revision=self.body["revision"], context=self.body["context"],
                          selection=dict(mode="selected",references=[pointer])),headers=f.headers)
            self.assertEqual(res.status_code,200,res.text)
            row, = res.json()["sources"]
            refs.append(pointer)
            items.append(dict(items[1],sourceId=row["sourceId"],versionId=row["versionId"]))
        self.submit(status=400)
        items.pop()
        refs.pop()
        review = self.submit()
        self.submit(review["scope"],409,items=list(reversed(items)))
        self.submit(review["scope"])
        self.assertEqual(len(self.control()["collection"]),8)
        self.empty = True
        self.assertIn("No matching",self.ask()["text"])
        missing.add("extra-7")
        self.ask(403)
        f.app.state.bound_chats.grants.clear()
        status=self.control()
        self.assertTrue(status["bound"])
        self.assertFalse(status["remembered"])
        self.assertNotIn("collection",status)
        self.ask(409)
        self.assertFalse(self.sent)

    def test_outside_context_requires_permission_and_stays_separate(self):
        self.submit(self.submit(mode="allow-outside")["scope"],mode="allow-outside")
        self.answer["extra"]="Additional context"
        text=self.ask()["text"]
        self.assertIn("**Outside explanation**",text)
        self.assertGreater(text.index("Additional context"),text.index("Source 1"))
        self.assertNotIn("Additional context",str(self.control()))

    def add_second_chat(self):
        f = self.fixture
        original = f.service.transport
        other = None

        def metadata(req):
            if req.url.path=="/api/sessions/chat-2/organization" and req.url.params["dt_workspace"]=="study":
                return httpx.Response(200,json={"session":{"id":"chat-2"}})
            return f.native(req)

        async def service(req):
            nonlocal other
            if req.url.path=="/internal/camus/source-chat":
                value = json.loads(req.content)
                if value["session"]=="chat-2":
                    if "handle" in value:
                        self.assertEqual(value["expected"],other)
                        other=value["handle"]
                    return httpx.Response(200,json={"handle":other})
            return await original.handle_async_request(req)

        f.app.state.native_context_resolver.transport = httpx.MockTransport(metadata)
        f.service.transport = httpx.MockTransport(service)
        return lambda: other

    def test_same_book_policy_and_evidence_survive_independent_mode_change(self):
        second_handle = self.add_second_chat()
        f = self.fixture
        first = dict(self.body, selection=dict(mode="selected", references=self.body["selection"]["references"][:1]),
                     document=dict(self.body["document"], items=self.body["document"]["items"][:1]))
        second = dict(first, document=dict(first["document"], mode="allow-outside",
                                            recipient=f.pointer("tutor","conversation","chat-2","study")))

        def provider(req):
            data = json.loads(req.content)
            self.assertEqual(set(data),{"messages","model","stream"})
            self.assertEqual(json.loads(data["messages"][1]["content"])["passages"],
                             [dict(index=0,text="fixture-quote")])
            self.sent.append(True)
            msg = dict(role="assistant",content=json.dumps(self.answer))
            return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

        f.app.state.provider_bridge.transport = httpx.MockTransport(provider)
        for self.body in (first,second):
            self.submit(self.submit()["scope"])
        other = dict(handle=second_handle(),session="chat-2")
        before = self.control()
        self.assertEqual(before["mode"],"allow-outside")
        self.answer = dict(matches=[dict(index=0,excerpt="quote")])
        original = self.ask()["text"]
        self.assertIn("#camus-source-",original)
        self.assertNotIn("Outside explanation",original)
        self.answer["extra"] = "Separate background"
        self.assertIn("**Outside explanation**",self.ask(**other)["text"])
        self.body = first
        self.assertEqual(self.control()["mode"],"sources-only")
        self.submit(self.submit(mode="allow-outside")["scope"],mode="allow-outside")
        f.app.state.bound_chats.grants.clear()
        self.assertEqual(self.control()["mode"],"allow-outside")
        self.assertIn("**Outside explanation**",self.ask()["text"])
        self.body = second
        self.assertEqual(self.control(),before)
        self.assertIn("**Outside explanation**",self.ask(**other)["text"])
        self.assertEqual(len(self.sent),4)

    def test_two_chats_keep_separate_choices_after_restart_and_disconnect(self):
        f = self.fixture
        second_handle = self.add_second_chat()
        first = self.body
        self.submit(self.submit()["scope"])
        self.body = dict(first,selection=dict(mode="selected", references=first["selection"]["references"][1:]),
            document=dict(first["document"],recipient=f.pointer("tutor","conversation","chat-2","study"),
                          items=first["document"]["items"][1:]))
        self.submit(self.submit()["scope"])
        other = second_handle()
        self.assertNotEqual(other,self.handle)
        f.app.state.bound_chats.grants.clear()
        second = self.control()
        self.assertEqual([x["name"] for x in second["collection"]],["Book 2"])
        self.ask(409,handle=other,session="chat-1")
        self.control("disconnect",revision=second["revision"])
        self.body = first
        self.assertEqual([x["name"] for x in self.control()["collection"]],["Book 1","Book 2"])
        self.assertIn("fixture-two",self.ask()["text"])
        self.assertEqual(len(self.sent),1)

    def test_removed_handle_while_answer_pending_withholds_result(self):
        self.submit(self.submit()["scope"])
        self.after = lambda:setattr(self,"handle",None)
        self.ask(409)
        self.assertEqual(len(self.sent),1)

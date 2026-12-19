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

    def test_two_chats_keep_separate_choices_after_restart_and_disconnect(self):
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
        first = self.body
        self.submit(self.submit()["scope"])
        self.body = dict(first,selection=dict(mode="selected", references=first["selection"]["references"][1:]),
            document=dict(first["document"],recipient=f.pointer("tutor","conversation","chat-2","study"),
                          items=first["document"]["items"][1:]))
        self.submit(self.submit()["scope"])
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

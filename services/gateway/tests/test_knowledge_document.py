"""Knowledge never resolves by display name, path supplied by a client or stale cache."""
import hashlib
import json
import unittest

import httpx
import test_study_evidence as fixtures
from knowledge_document import member_key


def register_second_source(test):
    """Reuse the second synthetic PDF through a native Knowledge grant."""
    f = test.fixture
    workspace = test.body["context"]["reference"]["id"]
    base, path = "account:kb:lenses", "Field notes/Bench.pdf"
    key = member_key(base, path)
    pointer = f.pointer("tutor","knowledge-document",key,workspace)
    registry = [dict(id=base, name="Same title", available=True, statistics={})]
    previous = f.service.transport

    async def transport(req):
        prefix = "/api/knowledge-bases"
        if not req.url.path.startswith(prefix):
            return await previous.handle_async_request(req)
        test.assertEqual(req.url.params["dt_workspace"],workspace)
        if req.url.path == prefix:
            return httpx.Response(200,json=registry)
        files = prefix+"/"+base+"/files"
        if req.url.path == files:
            return httpx.Response(200,json=dict(files=[dict(type="file",name=path,size=42,modified=100)]))
        test.assertEqual(req.url.path, files+"/"+path)
        return httpx.Response(200,content=b"p"*42)

    f.service.transport = httpx.MockTransport(transport)
    result = f.client.post("/gateway/study-context/materials/library/capture",
        json=dict(revision=test.body["revision"], context=test.body["context"],
                  selection=dict(mode="selected",references=[pointer])),headers=f.headers)
    test.assertEqual(result.status_code,200,result.text)
    source, = result.json()["sources"]
    test.body["selection"]["references"][1] = pointer
    test.body["document"]["items"][1].update(sourceId=source["sourceId"],versionId=source["versionId"])
    return registry


class KnowledgeDocument(unittest.TestCase):
    def setUp(self):
        fixtures.StudyEvidence.setUp(self)
        f = self.fixture
        self.base = "workspace:study:kb:science"
        self.path = "Optics/Unit 1 #é.txt"
        self.content = b"fixture-quote"
        self.sha = hashlib.sha256(self.content).hexdigest()
        self.rows = [dict(id=self.base, name="Same title", available=True, statistics={}),
                     dict(id="admin:kb:science", name="Same title", available=True, statistics={})]
        self.files = [dict(name=self.path, type="file", size=len(self.content), modified=23.5),
                      dict(name="Optics", type="folder"),dict(name="../bad",type="file")]
        self.sent = []
        self.native = []
        self.denied = False
        self.path_prefix = "/api/knowledge-bases/" + self.base + "/files"
        self.context = f.pointer("tutor","workspace","study",None)
        self.pointer = f.pointer("tutor","knowledge-base",self.base,"study")
        self.member = f.pointer("tutor","knowledge-document",member_key(self.base,self.path),"study")

        def handle(req):
            path = req.url.path
            if path.startswith("/api/knowledge-bases"):
                self.assertEqual(req.url.params["dt_workspace"],"study")
                self.assertEqual(req.method,"GET")
                self.native.append(path)
                if path == "/api/knowledge-bases":
                    return httpx.Response(200,json=self.rows)
                if self.denied:
                    return httpx.Response(403)
                if path == self.path_prefix:
                    return httpx.Response(200,json={"files":self.files})
                self.assertEqual(path,self.path_prefix+"/"+self.path)
                self.assertNotIn("x-gateway-internal-secret",req.headers)
                return httpx.Response(200,content=self.content)
            if path.endswith("/documents/search"):
                self.assertEqual(req.headers["x-document-format"],"txt")
                self.sent.append(json.loads(req.content))
                return httpx.Response(200,json={"sha256":self.sha})
            return f.handle(req)
        f.service.transport = httpx.MockTransport(handle)

    def call(self,action,pointer,status=200,doc=None):
        f = self.fixture
        body = dict(context=self.context,selection=dict(mode="selected",references=[pointer]))
        if action != "knowledge":
            body.update(revision=f.body["revision"])
        if doc is not None:
            body.update(document=doc)
        res = f.client.post("/gateway/study-context/materials/library/"+action,json=body,headers=f.headers)
        self.assertEqual(res.status_code,status,res.text)
        return res.json()

    def connect(self):
        old = self.fixture.service.transport
        self.kind = "obsidian"
        self.binding = "b"*64
        self.excerpt = "Focus on the lens."
        self.during = lambda: None

        async def handler(req):
            if req.url.path != "/internal/camus/connected":
                return await old.handle_async_request(req)
            self.assertEqual(req.url.params["dt_workspace"], "study")
            self.assertIn("x-gateway-internal-secret", req.headers)
            body = json.loads(req.content)
            self.assertEqual(body["ref"], self.base)
            result = dict(kind=self.kind, searchable=self.kind != "subagent", revision=self.binding)
            if "query" in body:
                self.assertEqual(body, dict(ref=self.base, revision=self.binding, query="lens"))
                self.sent.append("lens")
                self.during()
                result.update(hits=[dict(id="f"*64, title="Field", text=self.excerpt, private="secret")])
            return httpx.Response(200, json=result)

        self.fixture.service.transport = httpx.MockTransport(handler)

    def use(self, action, status=200, **doc):
        return self.call("connected/"+action, self.pointer, status, doc)

    def test_connected_scope_and_revocation(self):
        self.connect()
        self.kind = "subagent"
        self.assertEqual(self.use("open"), dict(agent=True, available=False))
        self.kind = "obsidian"
        access = self.use("open")["access"]
        self.assertEqual(self.sent, [])
        self.use("search", 400, access=access, query="lens", path="guess.md")
        result = self.use("search", access=access, query="lens")
        self.assertNotIn("secret", str(result))
        self.use("close", access=access)
        self.use("check", 409, access=access)
        access = self.use("open")["access"]
        self.binding = "c"*64
        self.use("search", 409, access=access, query="lens")
        self.binding = "b"*64
        self.use("check", 409, access=access)
        access = self.use("open")["access"]
        self.during = lambda: self.rows[0].update(available=False)
        self.use("search", 403, access=access, query="lens")
        self.rows[0].update(available=True)
        self.use("check", 409, access=access)
        self.assertEqual(self.sent, ["lens", "lens"])

    def test_connected_expiry_and_review_binding(self):
        from unittest.mock import patch
        self.connect()
        with patch("connected_study.monotonic",return_value=1200):
            access = self.use("open")["access"]
        with patch("connected_study.monotonic",return_value=1500):
            self.use("search",409,access=access,query="lens")
        self.assertFalse(self.sent)
        for changes in (dict(engine="classroom"), dict(question="Different?"), dict(query="other")):
            access = self.use("open")["access"]
            hit, = self.use("search",access=access,query="lens")["hits"]
            options = dict(access=access,engine="tutor",hit=hit["id"],query="lens",question="Where?")
            with patch("connected_study.route",return_value=dict(model="Test",provider="Local",stamp="one")):
                ticket = self.use("review",**options)["ticket"]
                self.use("generate",409,ticket=ticket,**dict(options,**changes))
        self.assertEqual(self.sent,["lens"]*3)

    def test_end_connected_access_while_model_is_working(self):
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from unittest.mock import patch
        self.connect()
        started, stopped = Event(), Event()

        async def hold(*args, **kwargs):
            started.set()
            try:
                await asyncio.sleep(12)
                self.fail("Generation outlived access")
            finally:
                stopped.set()

        access = self.use("open")["access"]
        hit, = self.use("search",access=access,query="lens")["hits"]
        options = dict(access=access,engine="tutor",hit=hit["id"],query="lens",question="What?")
        model = dict(stamp="pinned",model="Fixture",provider="Local")
        with patch("connected_study.route",return_value=model), patch("source_turn.route",return_value=model), \
                patch("source_turn.generate",hold), ThreadPoolExecutor(max_workers=1) as pool:
            ticket = self.use("review",**options)["ticket"]
            reply = pool.submit(self.use,"generate",409,ticket=ticket,**options)
            self.assertTrue(started.wait(5))
            self.use("close",access=access)
            self.assertNotIn("lens",str(reply.result(timeout=8)))
            self.assertTrue(stopped.is_set())
            self.assertEqual(self.sent,["lens","lens"])

    def test_connected_study_single_use_and_changed_text(self):
        from unittest.mock import patch
        self.connect()
        async def generate(service, principal, engine, model, options, citation, guard):
            await guard()
            self.assertEqual(options["mode"], "sources-only")
            self.assertEqual(citation["quote"], "Focus on the lens.")
            if engine == "classroom":
                self.excerpt = "Replacement."
            return {"excerpt": citation["quote"]}

        model = dict(stamp="pinned", model="Fixture", provider="Local")
        with patch("connected_study.route", return_value=model), patch("connected_study.checked_generation", generate):
            for engine in ("tutor","classroom"):
                access = self.use("open")["access"]
                hit, = self.use("search", access=access, query="lens")["hits"]
                options = dict(access=access, engine=engine, hit=hit["id"], query="lens", question="What?")
                ticket = self.use("review", **options)["ticket"]
                result = self.use("generate", 409 if engine=="classroom" else 200, ticket=ticket, **options)
                self.assertEqual("excerpt" in result, engine=="tutor")
                self.use("generate", 409, ticket=ticket, **options)

    def test_scoped_registered_files_and_same_metadata_replacement(self):
        self.assertEqual(self.call("knowledge",self.pointer)["files"],
                         [dict(name=self.path,id=self.member["reference"]["id"])])
        row, = self.call("capture",self.member)["sources"]
        self.assertNotIn("Optics",str(row))
        doc=dict(sourceId=row["sourceId"],versionId=row["versionId"],
                 options=dict(sha256=self.sha,first=1,last=1,query="fixture"))
        self.call("documents/search",self.member,doc=doc)
        self.assertEqual(self.sent,[doc["options"]])
        self.content=b"fixture-other"
        self.call("documents/search",self.member,409,doc)
        self.files[0]["modified"]+=1
        self.call("documents/search",self.member,409,doc)
        self.denied=True
        self.call("documents/search",self.member,403,doc)
        self.assertEqual(len(self.sent),1)

    def test_deletion_ambiguity_foreign_workspace_and_revocation(self):
        self.call("knowledge",self.fixture.pointer("tutor","knowledge-base",self.base,""),400)
        self.call("capture",self.fixture.pointer("tutor","knowledge-document",self.path,"study"),404)
        self.files.append(dict(self.files[0]))
        self.call("knowledge",self.pointer,409)
        self.call("capture",self.member,409)
        self.files.clear()
        self.call("capture",self.member,404)
        self.rows[0]["available"]=False
        self.call("capture",self.member,403)
        self.call("knowledge",self.pointer,403)
        self.rows.pop(0)
        self.call("capture",self.member,404)
        self.call("knowledge",self.pointer,404)
        self.assertFalse(self.sent)

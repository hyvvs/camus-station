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
        if doc:
            body.update(document=doc)
        res = f.client.post("/gateway/study-context/materials/library/"+action,json=body,headers=f.headers)
        self.assertEqual(res.status_code,status,res.text)
        return res.json()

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

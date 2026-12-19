import hashlib
import json
import unittest

import httpx
import test_source_turn as fixtures


class Comparison(unittest.TestCase):
    setUp = fixtures.StudyGeneration.setUp

    def provider_response(self, request):
        body = json.loads(request.content)
        self.assertEqual(set(body),{"messages","model","stream"})
        self.assertEqual(len(body["messages"]),2)
        self.assertEqual(json.loads(body["messages"][1]["content"]),
                         {"left":"fixture-quote","right":"fixture-two","question":"How do these compare?"})
        self.sent.append(True)
        if self.after:
            self.after()
        msg = dict(role="assistant",content=json.dumps(self.answer),**self.fields)
        return httpx.Response(200,json=dict(choices=[dict(message=msg,finish_reason="stop")]))

    def pair(self,chat=False):
        f = self.fixture
        self.right = dict(self.hit,quote="fixture-two",citationId="e"*64)
        self.changed = False
        raw = b'p'*42
        right_sha = hashlib.sha256(raw).hexdigest()
        def handle(request):
            if request.url.path.endswith("/file-1/download"):
                return httpx.Response(200,content=raw)
            if request.url.path.endswith("/file-1"):
                return httpx.Response(200,json=dict(f.handle(request).json(),sha256=right_sha))
            if request.url.path.endswith("/verify"):
                left = json.loads(request.content)["sha256"]==self.sha
                hit = self.hit if left else self.right
                return httpx.Response(200,json=dict(sha256=self.sha if left else right_sha,total=19,
                    text=("edited" if self.changed and not left else hit["quote"])+" secret",
                    citation=dict(hit,first=11,last=12)))
            return f.handle(request)
        f.service.transport = httpx.MockTransport(handle)
        self.body = {k:v for k,v in f.body.items() if k!="document"}
        if chat:
            self.body["context"]=f.pointer("tutor","workspace","study",None)
            self.body["selection"]["references"][1]=f.pointer(scope="study")
        items = []
        for i,ref in enumerate(self.body["selection"]["references"]):
            snap = f.client.post("/gateway/study-context/materials/library/capture",
                json=dict(self.body,selection=dict(mode="selected",references=[ref])),headers=f.headers)
            self.assertEqual(snap.status_code,200,snap.text)
            row = snap.json()["sources"][0]
            items.append(dict(sha256=self.sha if not i else right_sha,citation=self.right if i else self.hit,
                              first=11,last=12,sourceId=row["sourceId"],versionId=row["versionId"]))
        self.body["document"] = dict(items=items,question="How do these compare?",
            recipient=f.pointer("tutor","conversation","chat-1","study") if chat else self.stage)
        self.answer = dict(relation="contrasts",left=dict(excerpt="fixture-quote",focus="quote"),
                           right=dict(excerpt="fixture-two",focus="two"))

    def compare(self,key=None,status=200,**changes):
        f = self.fixture
        data = dict(self.body,document=dict(self.body["document"],**changes))
        if key:
            data["document"]["scope"] = key
        res = f.client.post("/gateway/study-context/materials/library/comparison/"+("compare" if key else "review"),
                            json=data,headers=f.headers)
        self.assertEqual(res.status_code,status,res.text)
        self.assertNotIn("secret",res.text)
        return res.json()

    def test_exact_pair_and_single_redemption(self):
        self.pair()
        key = self.compare()["scope"]
        self.assertFalse(self.sent)
        self.compare(key,409,question="Other")
        self.compare(key,400,tools=[])
        result = self.compare(key)
        self.assertEqual(result["relation"],"contrasts")
        self.assertEqual([x["citationId"] for x in result["claims"]],["c"*64,"e"*64])
        self.assertEqual(self.original,self.fixture.record())
        self.compare(key,409)
        self.assertEqual(len(self.sent),1)

    def test_tutor_substitution_and_withdrawal(self):
        self.pair(True)
        key = self.compare()["scope"]
        self.answer["right"]["excerpt"]="fixture-quote"
        self.compare(key,422)
        self.answer["right"]["excerpt"]="fixture-two"
        self.after = lambda:setattr(self,"changed",True)
        self.compare(self.compare()["scope"],409)
        self.changed=False
        key = self.compare()["scope"]
        self.fixture.denied["/api/materials/material-1"]=403
        self.compare(key,403)
        self.assertEqual(len(self.sent),2)

    def test_missing_support_and_untrusted_claims(self):
        self.pair()
        self.answer["left"]["focus"]="extra"
        self.compare(self.compare()["scope"],422)
        self.answer = {"unsupported":True}
        self.assertEqual(self.compare(self.compare()["scope"]),self.answer)
        self.fields["tool_calls"]=[{"name":"fetch"}]
        self.compare(self.compare()["scope"],422)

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
            if request.url.path.endswith(("/verify","/page")):
                left = json.loads(request.content)["sha256"]==self.sha
                hit = self.hit if left else self.right
                return httpx.Response(200,json=dict(sha256=self.sha if left else right_sha,total=19,page=hit["page"],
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

    def lesson(self,key=None,status=200,guided=False,**changes):
        kind = "course" if guided else "lesson"
        f = self.fixture
        data = dict(self.body,document=dict(self.body["document"],**changes))
        if key:
            data["document"]["scope"] = key
        res = f.client.post("/gateway/study-context/materials/library/comparison/"+(kind if key else kind+"-review"),
                            json=data,headers=f.headers)
        self.assertEqual(res.status_code,status,res.text)
        self.assertNotIn("secret",res.text)
        return res.json()

    def classroom(self):
        self.pair()
        f = self.fixture
        previous = f.service.transport
        # The single-passage fixture narrows its own selection in place.
        f.body["selection"] = dict(f.body["selection"])
        fixtures.StudyGeneration.setup_library(self,False)
        stages = f.service.transport

        async def route(req):
            adapter = stages if req.url.path in ("/api/stages","/api/stages/stage-new") else previous
            return await adapter.handle_async_request(req)
        f.service.transport = httpx.MockTransport(route)
        self.answer = dict(left=dict(excerpt="fixture-quote",gap="quote"),
                           right=dict(excerpt="fixture-two",gap="two"))

    def test_paired_lesson_binds_purpose_and_reopens_separate_cited_scenes(self):
        self.classroom()
        review = self.compare()
        self.lesson(review["scope"],409)
        key = self.lesson()["scope"]
        self.compare(key,409)
        self.lesson(key,409,question="Different")
        self.assertFalse(self.sent or self.created)
        self.assertEqual(self.lesson(key),{"lessonId":"stage-new"})
        self.lesson(key,409)
        self.assertEqual(len(self.sent),1)
        self.assertEqual(len(self.created),1)
        scenes = self.document["scenes"]
        self.assertEqual([s["type"] for s in scenes],["slide","slide","quiz"])
        for i,item in enumerate(self.body["document"]["items"]):
            self.assertIn(item["sha256"], self.document["stage"]["description"])
            self.assertIn(item["citation"]["citationId"], self.document["stage"]["description"])
            content = scenes[i]["content"]["canvas"]["elements"]
            self.assertIn(item["citation"]["quote"],content[1]["content"])
            self.assertIn(f"Source {i+1} · Unit 12",content[2]["content"])
            self.assertIn(item["sha256"][:12],content[2]["content"])
            question = scenes[2]["content"]["questions"][i]
            self.assertIn(item["sha256"][:12],question["analysis"])
        self.assertEqual(self.original,self.fixture.record())

    def test_no_lesson_on_missing_mixed_or_revoked_evidence(self):
        self.classroom()
        good = self.answer
        for bad in (dict(left=good["left"]), dict(good, right=good["left"]), dict(good, extra="other"),
                    dict(good,left=dict(excerpt="fixture-quote",gap="two"))):
            self.answer = bad
            self.lesson(self.lesson()["scope"],422)
        self.answer = {"unsupported":True}
        self.assertEqual(self.lesson(self.lesson()["scope"]),self.answer)
        self.answer = good
        self.after = lambda:setattr(self,"changed",True)
        self.lesson(self.lesson()["scope"],409)
        self.assertFalse(self.created)

    def test_paired_lesson_never_overwrites_edited_draft(self):
        self.classroom()
        self.draft_edited = True
        self.lesson(self.lesson()["scope"],409)
        self.assertEqual(self.document["scenes"],[{"title":"Learner edit"}])

    def test_registered_source_lost_after_review_never_creates_a_lesson(self):
        from test_knowledge_document import register_second_source
        self.classroom()
        registry = register_second_source(self)
        key = self.lesson()["scope"]
        entry = registry.pop()
        self.lesson(key,404)
        self.assertFalse(self.sent or self.created)
        registry.append(entry)
        self.after = registry.clear
        self.lesson(self.lesson()["scope"],404)
        self.assertEqual(len(self.sent),1)
        self.assertFalse(self.created)

    def test_paired_guidance_pauses_and_rechecks_both_originals(self):
        from test_source_course import CourseCases
        self.classroom()
        self.answer["relation"] = "qualifies"
        CourseCases.install_planner(self, paused=True)
        review = self.lesson(guided=True)
        self.lesson(review["scope"],409)
        self.assertFalse(self.sent)
        self.lesson(review["scope"],409,guided=True)
        self.assertEqual(len(self.document["scenes"]),2)
        record, = self.vault.list(self.owner,"study-draft")
        self.assertEqual(len(record["members"]),2)
        for value in ("fixture-quote","fixture-two","How do these compare?",self.lease["ticket"]):
            self.assertNotIn(value,str(record))
        draft, = CourseCases.draft(self,"status")["drafts"]
        data = dict(run=draft["run"],revision=draft["revision"])
        review = CourseCases.draft(self,"review-draft",**data)
        self.assertEqual(review["quotes"],["fixture-quote","fixture-two"])
        self.changed = True
        CourseCases.draft(self,"resume",409,scope=review["scope"],**data)
        self.assertEqual(self.retries,0)
        self.changed = False
        approval = CourseCases.draft(self,"review-draft",**data)
        result = CourseCases.draft(self,"resume",scope=approval["scope"],**data)
        self.assertEqual(result["lessonId"],"stage-generated")
        self.assertEqual((self.admissions,self.retries,len(self.sent)),(1,1,1))
        self.assertFalse(self.vault.list(self.owner,"study-draft"))
        status = CourseCases.post(self,"status").json()
        self.assertTrue(status["paired"])
        self.assertTrue(status["hasSources"])
        source, = self.vault.list(self.owner, "study-citation")
        self.assertEqual(source["relation"], "qualifies")
        self.assertEqual(len(source["claims"]), 2)
        question = dict(question="How do these compare?",agents=["camus-guide","camus-reader"])
        text = CourseCases.post(self,"discuss",**question).text
        self.assertIn("fixture-quote",text)
        self.assertIn("fixture-two",text)
        self.assertIn("Possible qualification",text)
        self.changed = True
        CourseCases.post(self,"discuss",409,**question)
        self.changed = False
        CourseCases.post(self,"revoke",revision=status["revision"])
        CourseCases.post(self,"discuss",409,**question)
        self.assertEqual(len(self.sent),2)
        self.assertEqual(len(self.document["scenes"]),3)

    def test_chat_cannot_create_a_lesson(self):
        self.pair(True)
        self.lesson(status=400)
        self.assertFalse(self.sent)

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

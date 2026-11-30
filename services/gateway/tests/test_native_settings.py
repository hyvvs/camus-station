"""Lossless model-default integration against isolated native API contracts."""
import copy
from dataclasses import replace
import json
import unittest
import httpx
import test_identity as fixture
from test_identity import AUTHORITY
import test_connections as connection_fixture

class NativeSettingsTests(unittest.TestCase):
    setUp_fixture=fixture.IdentityTests.setUp
    csrf=fixture.IdentityTests.csrf
    post=connection_fixture.ConnectionApiTests.post
    def setUp(self):
        self.setUp_fixture()
        sessions=self.app.state.gateway_sessions
        token,_=sessions.issue(AUTHORITY,"synthetic-native-admin-token")
        self.shell.cookies.set(self.config.session_cookie,token,domain="shell.localhost",path="/")
        self.service=self.app.state.native_settings
        self.service.config=replace(self.config,deeptutor_api_origin="http://tutor:8001",openmaic_api_origin="http://classroom:3000")
        self.tutor={"extension":{"untouched":True},"services":{"llm":{"profiles":[{"id":"old","models":[{"id":"old-model","model":"old","unusual":7}],"api_key":"****","customField":"preserve"}],"active_profile_id":"old","active_model_id":"old-model"},"task":{"mode":"reference","selection":{"profile_id":"old","model_id":"old-model"}},"embedding":{"profiles":[{"id":"embedding","custom":True}]}}}
        self.classroom={"revision":3,"allowUserKeys":True,"providers":[{"id":"old","preset":"other","extensions":{"preserve":True}}],"slots":[{"slot":"llm","locked":False,"assignment":"old:model","effective":{"status":"assigned"}},{"slot":"llm.outline","locked":False,"assignment":"old:task"}]}
        self.calls=[];self.reject=None;self.reject_after_write=False
        self.service.transport=httpx.MockTransport(self.native)
        self.provider=self.post("/connections/providers",{"revision":0,"name":"Synthetic models","kind":"openai-compatible","endpoint":"https://provider.example/v1","models":["model-a"],"capabilities":["chat"]}).json()
    def native(self,request):
        body=json.loads(request.content) if request.content else None
        self.calls.append((request.method,request.url.path,body))
        self.assertTrue(request.headers["authorization"].startswith("Bearer "))
        path=request.url.path
        if self.reject==path and not self.reject_after_write:return httpx.Response(503,json={"secret":"must never reach browser"})
        if request.url.host=="tutor":
            if request.method=="POST":
                if path.endswith("/provider"):
                    bucket=self.tutor["services"]["llm"];profile=body["profile"]
                    bucket["profiles"]=[p for p in bucket["profiles"] if p["id"]!=profile["id"]]+[profile]
                    bucket.update(active_profile_id=profile["id"],active_model_id=body["active_model_id"])
                elif path.endswith("/registry"):
                    self.tutor["services"]["llm"].update(active_profile_id=body["profile_id"],active_model_id=body["model_id"])
                elif path.endswith("/service"):self.tutor["services"][body["service"]]=body["config"]
            view={"catalog":self.tutor}
        elif path.endswith("probe-models"):return httpx.Response(200,json={"models":[{"id":"model-a"}]})
        else:
            if request.method=="PUT":
                self.assertEqual(body["revision"],self.classroom["revision"])
                change=body["change"]
                if change["kind"]=="provider":
                    self.classroom["providers"]=[p for p in self.classroom["providers"] if p["id"]!=change["id"]]+[change]
                else:
                    for slot in self.classroom["slots"]:
                        if slot["slot"] in change.get("set",{}):slot["assignment"]=change["set"][slot["slot"]]
                        if slot["slot"] in change.get("clear",[]):slot.pop("assignment",None)
                self.classroom["revision"]+=1
            view=self.classroom
        if self.reject==path and self.reject_after_write:return httpx.Response(503,json={"secret":"must never reach browser"})
        return httpx.Response(200,json=view)
    def review(self,targets=None):
        result=self.post("/connections/preview",{"provider":self.provider["id"],"model":"model-a","targets":targets or ["tutor","classroom"]})
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn("synthetic-native",result.text)
        return result.json()["review"]
    def test_apply_verify_idempotence_restore_preserves_native_options(self):
        before_tutor=copy.deepcopy(self.tutor);before_class=copy.deepcopy(self.classroom)
        review=self.review();self.assertTrue(all(method=="GET" for method,_,_ in self.calls))
        result=self.post("/connections/activate",{"review":review});self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.tutor["services"]["task"],before_tutor["services"]["task"])
        self.assertEqual(self.tutor["services"]["embedding"],before_tutor["services"]["embedding"])
        self.assertEqual(self.tutor["services"]["llm"]["profiles"][0],before_tutor["services"]["llm"]["profiles"][0])
        self.assertEqual(self.classroom["slots"][1],before_class["slots"][1]);self.assertEqual(self.classroom["providers"][0],before_class["providers"][0])
        writes=len([x for x in self.calls if x[0]!="GET"])
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.assertEqual(writes,len([x for x in self.calls if x[0]!="GET"]))
        view=self.shell.get("/gateway/connections");self.assertNotIn("api_key",view.text);self.assertEqual(view.json()["learning"]["model"],"model-a")
        self.assertEqual(self.post("/connections/providers/delete",{"id":self.provider["id"],"revision":self.provider["revision"]}).status_code,409)
        restored=self.post("/connections/restore",{"review":review});self.assertEqual(restored.status_code,200,restored.text)
        self.assertEqual(self.tutor["services"]["llm"]["active_profile_id"],"old");self.assertEqual(self.classroom["slots"][0]["assignment"],"old:model")
        self.assertIsNone(self.shell.get("/gateway/connections").json()["learning"])
        self.assertEqual(self.post("/connections/providers/delete",{"id":self.provider["id"],"revision":self.provider["revision"]}).status_code,200)
    def test_drift_after_review_refuses_without_writes(self):
        review=self.review();self.classroom["revision"]+=1
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)
        self.assertTrue(all(method=="GET" for method,_,_ in self.calls))
    def test_lock_and_missing_capability_cannot_be_bypassed(self):
        self.classroom["slots"][0]["locked"]=True
        result=self.post("/connections/preview",{"provider":self.provider["id"],"model":"model-a","targets":["tutor","classroom"]})
        self.assertEqual(result.status_code,409)
        self.assertEqual(self.post("/connections/preview",{"provider":self.provider["id"],"model":"unknown","targets":["tutor"]}).status_code,400)
    def test_classroom_preflight_failure_writes_neither_engine(self):
        review=self.review();self.reject="/api/provider/probe-models"
        response=self.post("/connections/activate",{"review":review});self.assertEqual(response.status_code,502)
        self.assertFalse(any(method=="PUT" or path.endswith("/provider") for method,path,_ in self.calls))
        self.assertNotIn("secret",response.text)
    def test_lost_write_response_rolls_back_defaults(self):
        review=self.review();self.reject="/api/settings/apply/provider";self.reject_after_write=True
        result=self.post("/connections/activate",{"review":review});self.assertEqual(result.status_code,502,result.text)
        self.assertEqual(self.tutor["services"]["llm"]["active_profile_id"],"old")
        self.assertEqual(self.classroom["slots"][0]["assignment"],"old:model")
    def test_restore_preserves_newer_native_default(self):
        review=self.review();self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.classroom["slots"][0]["assignment"]="new-native:choice"
        result=self.post("/connections/restore",{"review":review});self.assertEqual(result.status_code,409)
        self.assertEqual(self.classroom["slots"][0]["assignment"],"new-native:choice")
        self.assertEqual(self.tutor["services"]["llm"]["active_profile_id"],"old")
    def test_clear_inherited_slot_and_restore_empty_tutor(self):
        self.classroom["slots"][0].pop("assignment");self.tutor["services"]["llm"]={"profiles":[],"active_profile_id":None,"active_model_id":None}
        review=self.review();self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.assertEqual(self.post("/connections/restore",{"review":review}).status_code,200)
        self.assertNotIn("assignment",self.classroom["slots"][0]);self.assertEqual(self.tutor["services"]["llm"]["profiles"],[])
    def test_expired_review_and_cross_owner_review_denied(self):
        review=self.review();vault=self.app.state.connection_vault;owner=self.config.local_subject
        value=vault.get(owner,"review",review);value["expires"]=0;vault.put(owner,"review",review,value,value["revision"])
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)
        self.assertEqual(self.post("/connections/activate",{"review":"review-does-not-exist"}).status_code,404)

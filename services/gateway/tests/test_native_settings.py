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
            if path=="/api/partners":return httpx.Response(200,json=getattr(self,"partners",[]))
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
        self.assertNotIn("must never reach browser",response.text)
        self.assertEqual(response.json()["code"],"native_rejected")
        self.assertIn("model list",response.json()["detail"])
        self.assertIn("Connections & models",response.json()["detail"])
        self.reject=None
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
    def test_lost_write_response_rolls_back_defaults(self):
        review=self.review();self.reject="/api/settings/camus/apply/provider";self.reject_after_write=True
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
    def test_empty_restore_keeps_partner_pins_and_additional_models_before_any_write(self):
        self.tutor["services"]["llm"] = {"profiles":[],"active_profile_id":None,"active_model_id":None}
        review = self.review()
        self.assertEqual(self.post("/connections/activate", {"review":review}).status_code,200)
        profiles = self.tutor["services"]["llm"]["profiles"]
        selected = profiles[0]["id"]
        for field in ("llm_selection","backup_llm_selection", "second_profile", "extra_model","headers"):
            with self.subTest(field=field):
                self.partners = []
                if field == "second_profile":
                    profiles.append({"id":"advanced","models":[]})
                elif field == "extra_model":
                    profiles[0]["models"].append({"id":"extra"})
                elif field == "headers":
                    profiles[0]["extra_headers"] = {"X-Course":"saved"}
                else:
                    self.partners = [{field:{"profile_id":selected,"model_id":selected}}]
                self.calls.clear()
                response = self.post("/connections/restore", {"review":review})
                self.assertEqual(response.status_code,409)
                self.assertEqual(response.json()["code"],"native_conflict")
                self.assertTrue(all(call[0]=="GET" for call in self.calls))
                del profiles[1:]
                del profiles[0]["models"][1:]
                profiles[0]["extra_headers"] = {}
        self.assertEqual(self.post("/connections/restore", {"review":review}).status_code,200)

    def test_expired_review_and_cross_owner_review_denied(self):
        review=self.review();vault=self.app.state.connection_vault;owner=self.config.local_subject
        value=vault.get(owner,"review",review);value["expires"]=0;vault.put(owner,"review",review,value,value["revision"])
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)
        self.assertEqual(self.post("/connections/activate",{"review":"review-does-not-exist"}).status_code,404)

    def test_repeated_apply_verifies_current_defaults_without_writes(self):
        review=self.review();self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.tutor["services"]["llm"]["active_profile_id"]="old"
        before=copy.deepcopy((self.tutor,self.classroom));writes=len([c for c in self.calls if c[0]!="GET"])
        result=self.post("/connections/activate",{"review":review})
        self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(result.json()["code"],"native_drift")
        self.assertEqual((self.tutor,self.classroom),before);self.assertEqual(len([c for c in self.calls if c[0]!="GET"]),writes)

    def test_repeated_apply_detects_native_transport_and_saved_connection_drift(self):
        review=self.review(["tutor"]);self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        profile=self.tutor["services"]["llm"]["profiles"][-1];profile["base_url"]="https://native-edited.example/v1"
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)
        self.assertEqual(profile["base_url"],"https://native-edited.example/v1")
        profile["base_url"]="http://gateway:8000/internal/providers/v1"
        profile["binding"]="anthropic"
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)
        profile["binding"]="openai"
        changed=self.post("/connections/providers",{"id":self.provider["id"],"revision":self.provider["revision"],"name":"Native edit","kind":"openai-compatible","endpoint":"https://changed.example/v1","models":["model-a"],"capabilities":["chat"]})
        self.assertEqual(changed.status_code,200)
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,409)

    def test_reselection_retains_generated_profile_models_headers_and_native_options(self):
        review=self.review();self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        profile=self.tutor["services"]["llm"]["profiles"][-1]
        profile["extra_headers"]={"X-Native-Option":"retain"};profile["models"].append({"id":"additional-native-model","model":"native-extra"});profile["extension"]={"retain":True}
        provider=self.classroom["providers"][-1];provider["models"].append("native-extra");provider["options"]={"maxOutputTokens":137};provider["extension"]={"retain":True}
        before_profile=copy.deepcopy(profile);before_provider=copy.deepcopy(provider)
        self.tutor["services"]["llm"].update(active_profile_id="old",active_model_id="old-model");self.classroom["slots"][0]["assignment"]="old:model"
        next_review=self.review();self.assertEqual(self.post("/connections/activate",{"review":next_review}).status_code,200)
        self.assertEqual(self.tutor["services"]["llm"]["profiles"][-1],before_profile)
        self.assertEqual(self.classroom["providers"][-1],before_provider)

    def test_secret_only_review_change_blocks_both_defaults(self):
        self.tutor["_camus_revision"] = "synthetic-old"
        review = self.review()
        self.tutor["_camus_revision"] = "synthetic-new"
        self.calls.clear()
        res = self.post("/connections/activate", {"review": review})
        self.assertEqual(res.status_code,409)
        self.assertEqual(res.json()["code"], "native_conflict")
        self.assertNotIn("synthetic-new", res.text)
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_replaced_bridge_key_blocks_empty_restore_before_classroom_write(self):
        import hashlib
        self.tutor["services"]["llm"] = {"profiles":[],"active_profile_id":None,"active_model_id":None}
        review = self.review()
        self.assertEqual(self.post("/connections/activate", {"review":review}).status_code,200)
        saved = self.tutor["services"]["llm"]["profiles"][0]
        expected = hashlib.sha256(saved["api_key"].encode()).hexdigest()
        saved["api_key"] = "independent-rotation"
        before = copy.deepcopy((self.classroom, self.tutor))
        def rotated(request):
            if "x-camus-managed" in request.headers:
                self.assertEqual(request.method, "GET")
                self.assertEqual(request.headers["x-camus-managed"], expected)
                return httpx.Response(412)
            return self.native(request)
        self.service.transport = httpx.MockTransport(rotated)
        self.calls.clear()
        result = self.post("/connections/restore", {"review":review})
        self.assertEqual(result.status_code,409)
        self.assertEqual((self.classroom,self.tutor),before)
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_conflict_at_chat_commit_never_undoes_a_concurrent_default(self):
        from native_settings import fingerprint

        review = self.review()
        before = copy.deepcopy(self.classroom)
        attempts = []
        def concurrent(request):
            if request.url.host == "tutor" and request.method == "POST":
                attempts.append(request.url.path)
                self.assertEqual(request.headers["if-match"], '"' + fingerprint(self.tutor) + '"')
                # A parallel editor selected the same default immediately before
                # this request. The rejected writer must not compensate that edit.
                self.native(request)
                return httpx.Response(412, json={"detail": "private"})
            return self.native(request)

        self.service.transport = httpx.MockTransport(concurrent)
        response = self.post("/connections/activate", {"review": review})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()["code"], "native_conflict")
        self.assertNotIn("private", response.text)
        self.assertEqual(attempts, ["/api/settings/camus/apply/provider"])
        self.assertNotEqual(self.tutor["services"]["llm"]["active_profile_id"], "old")
        self.assertEqual(self.classroom, before)

    def test_missing_compare_route_never_falls_back_to_unconditional_write(self):
        self.reject = None
        review = self.review(["tutor"])
        before = copy.deepcopy(self.tutor)
        def legacy(request):
            if request.url.path.startswith("/api/settings/camus/"):
                return httpx.Response(404)
            return self.native(request)

        self.service.transport = httpx.MockTransport(legacy)
        response = self.post("/connections/activate", {"review": review})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.tutor, before)
        self.assertFalse(any(method == "POST" for method, _, _ in self.calls))

    def test_native_edit_during_first_engine_write_keeps_second_engine_choice(self):
        review=self.review();original=self.native
        def changed(request):
            response=original(request)
            if request.url.host=="tutor" and request.method=="POST" and request.url.path.endswith("/provider"):
                self.classroom["slots"][0]["assignment"]="new-native:choice";self.classroom["revision"]+=1
            return response
        self.service.transport=httpx.MockTransport(changed)
        result=self.post("/connections/activate",{"review":review})
        self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(self.classroom["slots"][0]["assignment"],"new-native:choice")
        self.assertEqual(self.tutor["services"]["llm"]["active_profile_id"],"old")

    def test_old_review_cannot_restore_over_a_new_review_of_the_same_model(self):
        first=self.review();self.assertEqual(self.post("/connections/activate",{"review":first}).status_code,200)
        second=self.review();self.assertEqual(self.post("/connections/activate",{"review":second}).status_code,200)
        before=copy.deepcopy((self.tutor,self.classroom))
        result=self.post("/connections/restore",{"review":first})
        self.assertEqual(result.status_code,409,result.text);self.assertEqual((self.tutor,self.classroom),before)
        self.assertEqual(self.shell.get("/gateway/connections").json()["learning"]["review"],second)

    def test_single_engine_apply_preserves_other_engine_and_repeated_apply_ignores_unrelated_settings(self):
        before=copy.deepcopy(self.classroom);review=self.review(["tutor"])
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.assertEqual(self.classroom,before)
        self.tutor["services"]["embedding"]["customSetting"]="native edit"
        self.assertEqual(self.post("/connections/activate",{"review":review}).status_code,200)
        self.assertEqual(self.post("/connections/restore",{"review":review}).status_code,200)
        self.assertEqual(self.classroom,before);self.assertEqual(self.tutor["services"]["embedding"]["customSetting"],"native edit")

    def test_restore_history_checks_intervening_overlapping_choice(self):
        first=self.review(["tutor"]);self.assertEqual(self.post("/connections/activate",{"review":first}).status_code,200)
        second=self.review(["tutor"]);self.assertEqual(self.post("/connections/activate",{"review":second}).status_code,200)
        third=self.review(["classroom"]);self.assertEqual(self.post("/connections/activate",{"review":third}).status_code,200)
        changes={v["id"]:v for v in self.shell.get("/gateway/connections").json()["changes"]}
        self.assertFalse(changes[first]["canRestore"]);self.assertTrue(changes[second]["canRestore"]);self.assertTrue(changes[third]["canRestore"])
        before=copy.deepcopy((self.tutor,self.classroom))
        self.assertEqual(self.post("/connections/restore",{"review":first}).status_code,409)
        self.assertEqual((self.tutor,self.classroom),before)
        self.assertEqual(self.post("/connections/restore",{"review":second}).status_code,200)
        self.assertEqual(self.post("/connections/restore",{"review":first}).status_code,200)
        self.assertEqual(self.post("/connections/restore",{"review":third}).status_code,200)
        self.assertIsNone(self.shell.get("/gateway/connections").json()["learning"])
        self.assertEqual(self.tutor["services"]["llm"]["active_profile_id"],"old")
        self.assertEqual(self.classroom["slots"][0]["assignment"],"old:model")

    def test_edited_managed_route_is_never_overwritten_by_reselection(self):
        first=self.review(["tutor"]);self.assertEqual(self.post("/connections/activate",{"review":first}).status_code,200)
        profile=self.tutor["services"]["llm"]["profiles"][-1];profile["base_url"]="https://native-edited.example/v1"
        self.tutor["services"]["llm"].update(active_profile_id="old",active_model_id="old-model")
        second=self.review(["tutor"]);before=copy.deepcopy((self.tutor,self.classroom));writes=len([c for c in self.calls if c[0]!="GET"])
        self.assertEqual(self.post("/connections/activate",{"review":second}).status_code,409)
        self.assertEqual((self.tutor,self.classroom),before);self.assertEqual(len([c for c in self.calls if c[0]!="GET"]),writes)

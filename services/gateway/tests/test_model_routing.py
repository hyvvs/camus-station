"""Only disposable owners and native-shaped providers. No network or personal data."""
import copy
import json
import unittest

import httpx

import test_native_settings as fixture
from capability_readiness import TUTOR


class RoutingTests(unittest.TestCase):
    setUp_fixture = fixture.NativeSettingsTests.setUp_fixture
    csrf = fixture.NativeSettingsTests.csrf
    post = fixture.NativeSettingsTests.post

    def setUp(self):
        fixture.NativeSettingsTests.setUp(self)
        self.writes = []
        self.drop_response = False
        for key in TUTOR:
            self.tutor["services"][key] = {
                "profiles": [{"id": name, "name": name, "models": [{"id": "m", "model": name+"-model"}],
                              "api_key": "never-display", "x": {"retain": True}} for name in ("alpha","beta")],
                "active_profile_id":"alpha", "active_model_id":"m"}
        self.tutor["services"]["task"].update(mode="inherit", overrides={"other":{"mode":"inherit"}})
        self.classroom = {"revision":1, "allowUserKeys":True, "slots":[], "providers":[
            {"id":"p","key":{"mask":"never-display"},"source":"workspace",
             "capabilities":{"chat":{"models":[{"id":"model:a"},{"id":"no-tools","capabilities":{"tools":False}}]},
                             "tts":{"models":[{"id":"voice"}]}, "image":{"models":[{"id":"brush"}]},
                             "webSearch":{"models":[]}}}]}
        for key,capability in [("llm","chat"),("agent","chat"),("agent.title","chat"),("course.outline","chat"),
                               ("image","image"),("tts","tts"),("webSearch","webSearch")]:
            self.classroom["slots"].append({"slot":key,"locked":key=="llm","capability":capability,
                "configOnly":key=="agent.title","effective":{"status":"unassigned"}})

    def native(self, request):
        tutor = request.url.host == "tutor"
        if request.method=="GET":
            if request.url.path=="/api/settings/readiness":
                return httpx.Response(200,json={"schema_version":"deeptutor.settings-readiness/v2","rows":[
                    dict(id="catalog."+k,state="enabled_verified",configured=True,enabled=True,
                         available=True,verified=True,required=False) for k in TUTOR]})
            if tutor:
                return httpx.Response(200,json={"catalog":self.tutor,"task_kinds":[{"id":"reading_quiz"},{"id":"other"}]})
            return httpx.Response(200,json=self.classroom)
        data = json.loads(request.content)
        self.writes.append(data)
        if tutor:
            self.assertEqual(request.url.path,"/api/settings/camus/apply/registry")
            self.assertIn("if-match", request.headers)
            if data["kind"]=="task_choice":
                choice = data["task"].copy()
                kind = choice.pop("task_kind",None)
                task = self.tutor["services"]["task"]
                if not kind:
                    task.update(choice)
                elif choice["mode"]=="global":
                    task["overrides"].pop(kind,None)
                else:
                    task["overrides"][kind]=choice
            else:
                bucket = self.tutor["services"][data["service"]]
                bucket["active_profile_id"]=data["profile_id"]
                if "model_id" in data:
                    bucket["active_model_id"]=data["model_id"]
        else:
            self.assertEqual(request.url.path,"/api/model-config")
            self.assertEqual(data["revision"],self.classroom["revision"])
            self.classroom["revision"]+=1
            for slot in self.classroom["slots"]:
                key = slot["slot"]
                if key in data["change"].get("clear",[]):
                    slot.pop("assignment",None)
                if key in data["change"].get("set",{}):
                    slot["assignment"]=data["change"]["set"][key]
        if self.drop_response:
            raise httpx.ReadTimeout("uncertain")
        return httpx.Response(200,json={})

    def routing(self,engine):
        response=self.shell.get("/gateway/connections/readiness")
        self.assertNotIn("never-display",response.text)
        self.assertNotIn("api_key",response.text)
        self.assertEqual(response.status_code,200)
        return next(e["routing"] for e in response.json()["engines"] if e["engine"]==engine)

    def choice(self,engine,key,part):
        r=self.routing(engine)
        row=next(row for row in r["rows"] if row["id"]==key)
        option=next((x for x in row["choices"] if x["label"]==part),None)
        if option is None:
            option=next(item for item in row["choices"] if part in item["label"])
        return dict(engine=engine,id=key,version=r["version"],choice=option["id"])

    def change(self,command,status=200,csrf=True):
        response=self.post("/connections/routing",command,csrf)
        self.assertEqual(response.status_code,status,response.text)
        return response.json()

    def undo(self,c,r,status=200):
        return self.change(dict(engine=c["engine"],id=c["id"],version=r["version"],undo=r["undo"]),status)

    def test_credential_only_change_invalidates_route_and_undo(self):
        self.tutor["_camus_revision"] = "synthetic-first"
        choice = self.choice("tutor","embedding","beta")
        written = self.change(choice)
        next_choice = self.choice("tutor","embedding","alpha")
        self.tutor["_camus_revision"] = "synthetic-rotated"
        self.writes.clear()
        self.change(next_choice,409)
        self.undo(choice,written,409)
        self.assertFalse(self.writes)
        self.assertNotIn("synthetic-rotated",json.dumps(self.routing("tutor")))

    def test_direct_write_between_snapshot_and_commit_wins(self):
        from native_settings import fingerprint

        choice = self.choice("tutor", "embedding", "beta")
        def race(request):
            if request.method == "POST" and request.url.host == "tutor":
                # A native admin selects a third model after the shared review.
                service = self.tutor["services"]["embedding"]
                service["profiles"].append({"id": "gamma", "models": [{"id": "g"}]})
                service.update(active_profile_id="gamma", active_model_id="g")
                if request.headers.get("if-match") not in (None, '"' + fingerprint(self.tutor) + '"'):
                    return httpx.Response(412)
            return self.native(request)

        self.service.transport = httpx.MockTransport(race)
        self.assertEqual(self.change(choice, 409)["code"], "native_conflict")
        self.assertEqual(self.tutor["services"]["embedding"]["active_profile_id"], "gamma")
        self.assertFalse(self.writes)

    def test_change_and_undo_every_tutor_service(self):
        before=copy.deepcopy(self.tutor)
        for key in TUTOR:
            choice=self.choice("tutor",key,"beta")
            result=self.change(choice)
            self.assertNotIn("never-display",str(self.writes))
            self.undo(choice,result)
            self.assertEqual(self.tutor["services"][key]["active_profile_id"],"alpha")
        self.assertEqual(self.tutor["services"]["task"]["mode"],"inherit")
        self.assertEqual(self.tutor["services"]["task"]["overrides"],before["services"]["task"]["overrides"])
        for key in TUTOR:
            self.assertEqual(self.tutor["services"][key]["profiles"],before["services"][key]["profiles"])

    def test_background_task_pins_keep_every_other_service_and_unknown_options(self):
        before=copy.deepcopy(self.tutor)
        c=self.choice("tutor","task.reading_quiz","Chat · beta")
        r=self.change(c)
        self.assertEqual(self.writes[-1]["task"],{"task_kind":"reading_quiz","mode":"reference",
            "selection":{"profile_id":"beta","model_id":"m"}})
        self.undo(c,r)
        self.assertEqual(self.tutor,before)
        self.tutor["services"]["task"]["overrides"]["other"]["custom"]=42
        row=next(x for x in self.routing("tutor")["rows"] if x["id"]=="task.other")
        self.assertEqual(row["choices"],[])

    def test_native_authority_and_cross_role_guards(self):
        rows={r["id"]:r for r in self.routing("classroom")["rows"]}
        self.assertFalse(rows["agent.title"]["choices"])
        self.assertFalse(rows["llm"]["choices"])
        self.assertNotIn("no-tools",str(rows["agent"]))
        self.assertNotIn("voice",str(rows["image"]))
        c=self.choice("classroom","tts","voice")
        self.change(c,403,False)
        self.change({**c,"id":"llm"},409)
        self.change({**c,"id":"image"},409)
        self.change({**c,"apiKey":"unknown"},400)
        self.classroom["revision"]+=1
        self.change(c,409)
        self.assertFalse(self.writes)

    def test_inheritance_off_reset_and_service_only_provider(self):
        for slot,ref in [("image","p:brush"),("tts","p:voice"),("webSearch","p"),("course.outline","p:model:a")]:
            c=self.choice("classroom",slot,ref.replace(":"," · ",1))
            r=self.change(c)
            self.assertEqual(self.writes[-1]["change"],{"kind":"slots","set":{slot:ref}})
            self.undo(c,r)
            self.assertEqual(self.writes[-1]["change"],{"kind":"slots","clear":[slot]})
            self.change(self.choice("classroom",slot,"Off"))
            self.assertEqual(self.writes[-1]["change"]["set"][slot],None)

    def test_preserve_advanced_fields_with_exact_undo(self):
        original={"model":"p:old","thinking":{"mode":"auto"},"fallback":"q:backup","contextWindow":19000,"api":"test"}
        slot=self.classroom["slots"][1]
        slot["assignment"]=original
        c=self.choice("classroom","agent","p · model:a")
        r=self.change(c)
        self.assertEqual(slot["assignment"],{**{k:v for k,v in original.items() if k!="thinking"},"model":"p:model:a"})
        self.undo(c,r)
        self.assertEqual(slot["assignment"],original)

    def test_lost_reply_has_one_mutation_and_no_overwrite_after_a_newer_edit(self):
        self.drop_response=True
        c=self.choice("tutor","embedding","beta")
        result=self.change(c)
        self.assertEqual(len(self.writes),1)
        self.tutor["services"]["embedding"]["custom"]=True
        self.undo(c,result,409)
        self.assertEqual(len(self.writes),1)

    def test_changed_destination_never_reuses_previous_secret_implicitly(self):
        v=dict(name="User",revision=0,kind="openai-compatible",endpoint="https://first.example/v1",apiKey="never-display")
        saved=self.post("/connections/providers",v).json()
        v.pop("apiKey")
        v.update(endpoint="https://second.example/v1",id=saved["id"],revision=saved["revision"])
        self.assertEqual(self.post("/connections/providers",v).status_code,400)
        self.assertFalse(self.post("/connections/providers",{**v,"apiKey":""}).json()["hasKey"])

"""Synthetic protocol/HTTP fixture; no account, provider or model calls."""
from dataclasses import replace
import test_identity as identity_fixture
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
from app import create_app
from identity import GatewayConfig,hash_password,sso_destination
from deeptutor_client import SOCRATIC_NATIVE,git_blob
from test_chat_api import NativeFixture,SOURCE,NOTICE,ORIGIN

class HandoffFixture(NativeFixture):
    def __init__(self):super().__init__();self.projections=[];self.fail_projection=False
    def http(self,request):
        if request.url.path=="/internal/camus/skill-chat":
            if self.fail_projection:return __import__("httpx").Response(503,json={"detail":"private failure"})
            self.projections.append(json.loads(request.content))
            callback = getattr(self, "after_projection", None)
            if callback:
                self.after_projection = None
                callback()
            return __import__("httpx").Response(200,json={"nativeSessionId":self.session_id})
        if request.url.path=="/api/sessions/"+self.session_id+"/organization":return __import__("httpx").Response(200,json={"id":self.session_id,"preferences":{}})
        return super().http(request)

class NativeHandoffTests(unittest.TestCase):
    def test_typed_session_destinations_never_accept_arbitrary_paths(self):
        self.assertEqual(sso_destination("tutor","chat/unified_123"),"/chat/unified_123?dt_workspace=")
        for value in ["chat/../settings","chat//evil","chat/abc?next=evil","chat/abc#x","https://evil.test","chat/abc%2fdef"]:
            self.assertIsNone(sso_destination("tutor",value))
        self.assertIsNone(sso_destination("classroom","chat/unified_123"))

    def test_continuous_launch_uses_the_native_session_at_an_explicit_general_scope(self):
        identity_fixture.IdentityTests.setUp(self)
        config=replace(self.config,continuous_frontend=True,deeptutor_sync_login=True,deeptutor_api_origin="http://127.0.0.1:8001")
        native=HandoffFixture()
        with patch("chat_api.fetch_socratic",new=AsyncMock(return_value=(SOURCE,NOTICE))),patch("chat_api.SOCRATIC_BLOB",git_blob(SOURCE)),patch("chat_api.LICENSE_BLOB",git_blob(NOTICE)),patch("chat_api.DeepTutorClient",side_effect=native.client):
            app=create_app(config)
            with TestClient(app,base_url=ORIGIN) as client:
                token,_=app.state.gateway_sessions.issue(ORIGIN,"fixture-token");client.cookies.set(config.session_cookie,token)
                csrf=client.get("/gateway/auth/csrf").json()["csrfToken"]
                result=client.post("/gateway/skill-chats/open-native",json={"start":True},headers={"Origin":ORIGIN,"X-CSRF-Token":csrf})
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()["href"],"/chat/unified_test_1?dt_workspace=")
                self.assertEqual(len(native.projections),1);self.assertEqual(native.messages,[])

    def test_reopened_binding_follows_package_and_consent_through_native_round_trip(self):
        from skill_registry import SkillRegistry
        from skill_permissions import SkillPermissions, ReviewedSkill
        identity_fixture.IdentityTests.setUp(self)
        config = replace(self.config, continuous_frontend=True, deeptutor_sync_login=True,
                         deeptutor_api_origin="http://127.0.0.1:8001")
        native = HandoffFixture()
        with (patch("chat_api.fetch_socratic", new=AsyncMock(return_value=(SOURCE, NOTICE))),
              patch("chat_api.SOCRATIC_BLOB", git_blob(SOURCE)), patch("chat_api.LICENSE_BLOB", git_blob(NOTICE)),
              patch("chat_api.DeepTutorClient", side_effect=native.client)):
            app = create_app(config)
            with TestClient(app, base_url=ORIGIN) as client:
                token, principal = app.state.gateway_sessions.issue(ORIGIN, "fixture-token")
                client.cookies.set(config.session_cookie, token)
                headers = {"Origin": ORIGIN, "X-CSRF-Token": client.get("/gateway/auth/csrf").json()["csrfToken"]}
                base = "/gateway/skill-chats/"
                def post(path, **kw):
                    return client.post(base + path, headers=headers, json=kw)
                opened = post("open-native", start=True).json()
                owner, chat = config.local_subject, opened["chatId"]
                def saved():
                    return client.get(base + "native/" + native.session_id).json()["chat"]
                key = "socratic-tutor"
                registry = SkillRegistry(config.state_dir / "skills")
                policy = SkillPermissions(config.state_dir / "skill-permissions")
                grant = ReviewedSkill(key, opened["bindings"][0]["versionRef"], frozenset(), starter_pack=True)
                def enable(value):
                    rev = registry.detail(owner, key, workspace="personal")["enablementRevision"]
                    registry.set_enabled(owner, "personal", key, value, expected_revision=rev)
                def withdraw():
                    policy.decide(owner, "personal", chat, grant, "not-now")
                    policy.decide(owner, "personal", chat, grant, "allow")
                native.after_projection = withdraw
                self.assertEqual(post("open-native", chatId=chat).status_code, 409)
                self.assertEqual(post("open-native", chatId=chat).status_code, 200)
                enable(False)
                self.assertTrue(saved()["unavailable"])
                self.assertEqual(post("open-native", chatId=chat).status_code, 409)
                path = chat + "/binding"
                self.assertEqual(post(path, revision=saved()["revision"], action="pause").status_code, 200)
                enable(True)
                paused = saved()
                self.assertFalse(paused.get("blocked"))
                for change in (withdraw, lambda: (enable(False), enable(True))):
                    native.after_projection = change
                    self.assertEqual(post(path, revision=paused["revision"], action="resume").status_code, 409)
                    self.assertEqual(saved(), paused)
                    self.assertEqual(native.projections[-1]["bindings"][0]["status"], "paused")
                self.assertEqual(post(path, revision=paused["revision"], action="resume").status_code, 200)
                self.assertEqual(saved()["nativeSessionId"], native.session_id)
                self.assertFalse(native.messages)

    def test_native_handoff_preserves_mapping_and_binding_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            config=GatewayConfig(allowed_origins=(ORIGIN,"http://tutor.localhost:8080"),authority_origin=ORIGIN,
                local_username="fixture",local_subject="fixture-owner",
                password_verifier=hash_password("fixture-password"),session_secret=b"x"*32,state_dir=Path(tmp),
                internal_secret="y"*40,issuer=ORIGIN+"/gateway/auth",deeptutor_api_origin="http://127.0.0.1:8001",deeptutor_sync_login=True,dev_http=True)
            native=HandoffFixture()
            with patch("app.deeptutor_native_login",new=AsyncMock(return_value="fixture-token")),patch("chat_api.fetch_socratic",new=AsyncMock(return_value=(SOURCE,NOTICE))),patch("chat_api.SOCRATIC_BLOB",git_blob(SOURCE)),patch("chat_api.LICENSE_BLOB",git_blob(NOTICE)),patch("chat_api.DeepTutorClient",side_effect=native.client):
                app=create_app(config)
                with TestClient(app,base_url=ORIGIN) as client:
                    self.assertEqual(client.post("/gateway/skill-chats/open-native",json={"start":True}).status_code,403)
                    csrf=client.get("/gateway/auth/csrf").json()["csrfToken"];headers={"Origin":ORIGIN,"X-CSRF-Token":csrf}
                    login=client.post("/gateway/auth/login",json={"username":"fixture","password":"fixture-password"},headers=headers)
                    headers["X-CSRF-Token"]=login.json()["csrfToken"]
                    opened=client.post("/gateway/skill-chats/open-native",json={"start":True},headers=headers)
                    self.assertEqual(opened.status_code,200,opened.text);row=opened.json();chat_id=row["chatId"]
                    self.assertIn("dest=chat%2Funified_test_1",row["href"])
                    self.assertEqual(native.messages,[]);self.assertEqual(native.projections[0]["bindings"][0]["nativeName"],SOCRATIC_NATIVE)
                    again=client.post("/gateway/skill-chats/open-native",json={"chatId":chat_id},headers=headers).json()
                    self.assertEqual(again["nativeSessionId"],row["nativeSessionId"])
                    self.assertEqual(len(client.get("/gateway/skill-chats").json()["chats"]),1)
                    for action,status in [("pause","paused"),("resume","active"),("end",None),("attach","active")]:
                        response=client.post("/gateway/skill-chats/"+chat_id+"/binding",json={"revision":row["revision"],"action":action},headers=headers)
                        self.assertEqual(response.status_code,200,response.text);row=response.json()
                        self.assertEqual(row["bindings"][0]["status"] if row["bindings"] else None,status)
                        self.assertEqual(native.projections[-1]["bindings"][0]["status"] if native.projections[-1]["bindings"] else None,status)
                    native.fail_projection=True
                    failed=client.post("/gateway/skill-chats/"+chat_id+"/binding",json={"revision":row["revision"],"action":"pause"},headers=headers)
                    self.assertEqual(failed.status_code,503);self.assertNotIn("private failure",failed.text)
                    current=client.get("/gateway/skill-chats/native/"+row["nativeSessionId"]).json()["chat"]
                    self.assertEqual(current["revision"],row["revision"]);self.assertEqual(current["bindings"][0]["status"],"active")
                    self.assertEqual(client.post("/gateway/skill-chats/open-native",json={"chatId":"00000000-0000-0000-0000-000000000000"},headers=headers).status_code,404)
                    self.assertEqual(native.messages,[])

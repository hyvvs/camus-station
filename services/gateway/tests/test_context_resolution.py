"""Source-qualified native reads never choose a caller-supplied owner or fallback scope."""
from dataclasses import replace
import unittest
import httpx
from fastapi.testclient import TestClient
from app import create_app
import test_identity as fixture


class ContextResolutionTests(unittest.TestCase):
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        self.config=replace(self.config,continuous_frontend=True,deeptutor_sync_login=True,deeptutor_api_origin="http://tutor:8001")
        self.app=create_app(self.config);self.client=TestClient(self.app,base_url=self.config.authority_origin);self.addCleanup(self.client.close)
        self.token,_=self.app.state.gateway_sessions.issue(self.config.authority_origin,"synthetic.native.session")
        self.client.cookies.set(self.config.session_cookie,self.token)
        self.csrf=self.client.get("/gateway/auth/csrf").json()["csrfToken"]
        self.seen=[];self.failure=None;self.revoke=False;self.alias=False
        self.app.state.native_context_resolver.transport=httpx.MockTransport(self.native)

    def native(self,request):
        self.assertEqual(request.url.host,"tutor");self.assertEqual(request.headers["authorization"],"Bearer synthetic.native.session")
        self.assertNotIn("cookie",request.headers);self.seen.append((request.url.path,dict(request.url.params)))
        if self.failure:return httpx.Response(self.failure)
        if request.url.path=="/api/auth/status":return httpx.Response(200,json={"enabled":True,"authenticated":True,"user_id":"native-owner","username":self.config.local_username})
        if request.url.path=="/api/settings/workspace/registrations":return httpx.Response(200,json={"root":"private path","workspaces":[{"workspace_id":"native-general","kind":"general"},{"workspace_id":"study","kind":"workspace"}]})
        if self.revoke:self.app.state.gateway_sessions.revoke_all(self.config.local_subject)
        if request.url.path=="/api/sessions/chat-1/organization" and request.url.params.get("dt_workspace")=="study":
            return httpx.Response(200,json={"session":{"id":"other" if self.alias else "chat-1","title":"private title","preferences":{"private":"do not forward"}}})
        return httpx.Response(404)

    def call(self,kind="workspace",id="",workspace=None,extra=None,headers=None):
        body={"reference":{"engine":"tutor","kind":kind,"id":id},"workspace":workspace};body.update(extra or {})
        return self.client.post("/gateway/study-context/resolve",json=body,headers=headers or {"Origin":self.config.authority_origin,"X-CSRF-Token":self.csrf})

    def test_explicit_general_and_existing_workspace_resolve_without_private_metadata(self):
        for id in ("","study"):
            r=self.call(id=id);self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()["reference"],{"engine":"tutor","kind":"workspace","id":id});self.assertIsNone(r.json()["workspace"])
            self.assertEqual(r.json()["resolvedReference"],{"engine":"tutor","kind":"workspace","id":"native-general" if id=="" else id})
            self.assertEqual(r.json()["resolvedWorkspace"],r.json()["resolvedReference"])
        self.assertEqual(len(self.seen),4)

    def test_conversation_uses_only_the_explicit_workspace_and_metadata_endpoint(self):
        workspace={"engine":"tutor","kind":"workspace","id":"study"}
        r=self.call("conversation","chat-1",workspace);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["workspace"],workspace);self.assertNotIn("private",r.text)
        self.assertEqual(self.seen[-1],("/api/sessions/chat-1/organization",{"dt_workspace":"study"}))
        self.assertFalse(any(path=="/api/sessions/chat-1" for path,_ in self.seen))

    def test_wrong_or_missing_workspace_never_falls_back_to_general(self):
        self.assertEqual(self.call("conversation","chat-1").status_code,400)
        self.assertEqual(self.call(id="foreign").status_code,404)
        r=self.call("conversation","chat-1",{"engine":"tutor","kind":"workspace","id":""});self.assertEqual(r.status_code,404)
        self.assertEqual(self.seen[-1][1],{"dt_workspace":""})

    def test_client_owner_target_and_unsupported_kinds_are_rejected_without_reads(self):
        for extra in ({"owner":"another-owner"},{"url":"http://other"}):self.assertEqual(self.call(extra=extra).status_code,400)
        self.assertEqual(self.call("material","file").status_code,409);self.assertEqual(self.seen,[])

    def test_native_denial_and_malformed_identity_fail_closed(self):
        for code in (401,403,404):
            self.failure=code;self.assertEqual(self.call().status_code,code)
        self.failure=None
        self.app.state.native_context_resolver.transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"enabled":False,"authenticated":True,"user_id":"wrong"}))
        self.assertEqual(self.call().status_code,401)

    def test_wrong_native_reference_and_revocation_during_resolution_are_denied(self):
        workspace={"engine":"tutor","kind":"workspace","id":"study"}
        self.alias=True;self.assertEqual(self.call("conversation","chat-1",workspace).status_code,502)
        self.alias=False;self.revoke=True;self.assertEqual(self.call("conversation","chat-1",workspace).status_code,401)

    def test_missing_csrf_and_foreign_origin_make_no_native_requests(self):
        self.assertEqual(self.call(headers={"Origin":self.config.authority_origin}).status_code,403)
        self.assertEqual(self.call(headers={"Origin":"http://foreign.test","X-CSRF-Token":self.csrf}).status_code,403)
        self.assertEqual(self.seen,[])

    def test_opaque_ids_cannot_select_another_target_or_dot_segment(self):
        workspace={"engine":"tutor","kind":"workspace","id":"study"}
        self.assertEqual(self.call("conversation","..",workspace).status_code,404);self.assertEqual(self.seen,[])
        self.assertEqual(self.call("conversation","https://foreign.test/private",workspace).status_code,404)
        self.assertTrue(self.seen[-1][0].startswith("/api/sessions/"))
        self.assertEqual(self.seen[-1][1],{"dt_workspace":"study"})

    def test_native_redirect_timeout_and_incomplete_catalogue_never_become_empty_success(self):
        self.failure=302;self.assertEqual(self.call().status_code,502);self.assertEqual(len(self.seen),1)
        def timeout(request):raise httpx.ReadTimeout("synthetic timeout")
        self.app.state.native_context_resolver.transport=httpx.MockTransport(timeout)
        self.assertEqual(self.call().status_code,503)
        self.app.state.native_context_resolver.transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"enabled":True,"authenticated":True,"username":self.config.local_username,"user_id":"native-owner"}))
        self.assertEqual(self.call().status_code,502)

    def test_a_valid_but_different_native_owner_is_rejected(self):
        self.app.state.native_context_resolver.transport=httpx.MockTransport(lambda r:httpx.Response(200,json={"enabled":True,"authenticated":True,"username":"different-owner","user_id":"different-id"}))
        self.assertEqual(self.call().status_code,401)

    def test_missing_native_credential_cannot_resolve_a_context(self):
        token,_=self.app.state.gateway_sessions.issue(self.config.authority_origin);self.client.cookies.set(self.config.session_cookie,token)
        self.csrf=self.client.get("/gateway/auth/csrf").json()["csrfToken"]
        self.assertEqual(self.call().status_code,401);self.assertEqual(self.seen,[])


if __name__=="__main__":unittest.main()

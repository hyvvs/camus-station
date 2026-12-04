"""Durable current pointers preserve native authority, privacy and compare-and-swap."""
from dataclasses import replace
import unittest
import httpx
from fastapi.testclient import TestClient
from app import create_app
from study_context import KIND, RECORD
import test_context_resolution as resolution_fixture


class SelectedContextTests(unittest.TestCase):
    native = resolution_fixture.ContextResolutionTests.native

    def setUp(self):
        resolution_fixture.ContextResolutionTests.setUp(self)

    def select(self, id="", revision=0, kind="workspace", workspace=None, extra=None):
        return self.client.post("/gateway/study-context/select",json={"revision":revision,"reference":{"engine":"tutor","kind":kind,"id":id},"workspace":workspace,**(extra or {})},headers={"Origin":self.config.authority_origin,"X-CSRF-Token":self.csrf})

    def record(self):
        return self.app.state.connection_vault.get(self.config.local_subject,KIND,RECORD)

    def test_empty_metadata_does_not_assume_or_authorize_general(self):
        r=self.client.get("/gateway/study-context");self.assertEqual(r.status_code,200);self.assertEqual(r.json(),{"revision":0,"selection":None});self.assertEqual(self.seen,[])

    def test_select_and_readback_resolve_native_identity_without_content_or_actor_leak(self):
        selected=self.select();self.assertEqual(selected.status_code,200,selected.text);self.assertEqual(selected.json()["revision"],1)
        read=self.client.get("/gateway/study-context");self.assertEqual(read.status_code,200);self.assertEqual(read.json(),selected.json());self.assertNotIn("native-owner",read.text);self.assertNotIn("private",read.text)
        self.assertNotIn(b"native-general",self.app.state.connection_vault.path.read_bytes())

    def test_stale_revision_and_owner_spoof_do_not_overwrite_or_make_native_writes(self):
        self.assertEqual(self.select().status_code,200);before=self.record();self.seen.clear()
        self.assertEqual(self.select(id="study",revision=0).status_code,409);self.assertEqual(self.seen,[]);self.assertEqual(self.record(),before)
        self.assertEqual(self.select(revision=1,extra={"owner":"other"}).status_code,400)
        self.assertEqual(self.select(revision=True).status_code,400);self.assertEqual(self.record(),before)

    def test_native_scope_denial_and_mid_request_revocation_leave_no_new_record(self):
        scope={"engine":"tutor","kind":"workspace","id":"study"}
        self.assertEqual(self.select(id="chat-1",kind="conversation",workspace={**scope,"id":""}).status_code,404);self.assertIsNone(self.record())
        self.revoke=True;self.assertEqual(self.select(id="chat-1",kind="conversation",workspace=scope).status_code,401);self.assertIsNone(self.record())

    def test_current_pointer_survives_gateway_restart_with_native_readback(self):
        selected=self.select(id="study");self.assertEqual(selected.status_code,200)
        restarted=create_app(self.config);restarted.state.native_context_resolver.transport=httpx.MockTransport(self.native)
        with TestClient(restarted,base_url=self.config.authority_origin) as client:
            client.cookies.set(self.config.session_cookie,self.token);r=client.get("/gateway/study-context");self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json(),selected.json())

    def test_unknown_same_version_metadata_is_retained_and_new_versions_are_not_downgraded(self):
        self.assertEqual(self.select().status_code,200);record=self.record();record["futureField"]={"retain":True}
        self.app.state.connection_vault.put(self.config.local_subject,KIND,RECORD,record,1)
        self.assertEqual(self.select(id="study",revision=2).status_code,200);self.assertEqual(self.record()["futureField"],{"retain":True})
        record=self.record();record["schemaVersion"]=2;self.app.state.connection_vault.put(self.config.local_subject,KIND,RECORD,record,3)
        self.assertEqual(self.select(revision=4).status_code,409);self.assertEqual(self.record()["schemaVersion"],2)

    def test_native_actor_or_entity_change_cannot_silently_rebind_saved_context(self):
        self.assertEqual(self.select().status_code,200);before=self.record()
        def changed_actor(request):
            if request.url.path=="/api/auth/status":return httpx.Response(200,json={"enabled":True,"authenticated":True,"username":self.config.local_username,"user_id":"different-native-id"})
            return self.native(request)
        self.app.state.native_context_resolver.transport=httpx.MockTransport(changed_actor)
        self.assertEqual(self.client.get("/gateway/study-context").status_code,409);self.assertEqual(self.select(id="study",revision=1).status_code,409);self.assertEqual(self.record(),before)
        def changed_entity(request):
            if request.url.path=="/api/settings/workspace/registrations":return httpx.Response(200,json={"workspaces":[{"workspace_id":"changed-general","kind":"general"}]})
            return self.native(request)
        self.app.state.native_context_resolver.transport=httpx.MockTransport(changed_entity)
        self.assertEqual(self.client.get("/gateway/study-context").status_code,409);self.assertEqual(self.record(),before)

    def test_other_gateway_subject_does_not_read_an_existing_selected_pointer(self):
        self.assertEqual(self.select().status_code,200)
        other_config=replace(self.config,local_subject="another-context-owner")
        other=create_app(other_config)
        with TestClient(other,base_url=self.config.authority_origin) as client:
            token,_=other.state.gateway_sessions.issue(self.config.authority_origin);client.cookies.set(self.config.session_cookie,token)
            r=client.get("/gateway/study-context");self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json(),{"revision":0,"selection":None})


if __name__=="__main__":unittest.main()

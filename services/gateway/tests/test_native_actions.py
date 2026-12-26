"""Fixed native action forwarding, unchanged bytes and fail-closed writes."""
from dataclasses import replace
import json
import unittest
import httpx
from fastapi.testclient import TestClient
import test_identity as fixture
from app import create_app

class NativeActionsTests(unittest.TestCase):
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        self.config=replace(self.config,continuous_frontend=True,deeptutor_sync_login=True,deeptutor_api_origin='http://tutor:8001',openmaic_api_origin='http://classroom:3000',openmaic_delete_workspace_action='4'+'a'*41)
        self.app=create_app(self.config);self.client=TestClient(self.app,base_url=self.config.authority_origin);self.addCleanup(self.client.close)
        token,_=self.app.state.gateway_sessions.issue(self.config.authority_origin,'synthetic.native.session');self.client.cookies.set(self.config.session_cookie,token)
        self.calls=[];self.status=200;self.content_type='text/x-component';self.body=b'0:{"a":{"deleted":true}}\n';self.redirect=None
        self.app.state.native_actions.transport=httpx.MockTransport(self.native)
    def native(self,request):
        self.calls.append(request)
        self.assertEqual(str(request.url),'http://classroom:3000/workspace');self.assertEqual(request.method,'POST')
        self.assertEqual(request.headers['next-action'],self.config.openmaic_delete_workspace_action)
        self.assertTrue(request.headers['authorization'].startswith('Bearer '));self.assertNotIn('cookie',request.headers)
        self.assertEqual(request.headers['origin'],self.config.authority_origin);self.assertEqual(request.headers['x-forwarded-host'],'shell.localhost:8080')
        self.assertEqual(json.loads(request.content),['native-session-1'])
        headers={'content-type':self.content_type}
        if self.redirect:headers['x-action-redirect']=self.redirect
        return httpx.Response(self.status,content=self.body,headers=headers)
    def post(self,body=None,headers=None):
        csrf=self.client.get('/gateway/auth/csrf').json()['csrfToken']
        return self.client.post('/gateway/engines/classroom/actions/delete-workspace',json=body or {'id':'native-session-1'},headers={'Origin':self.config.authority_origin,'X-CSRF-Token':csrf,**(headers or {})})
    def test_only_fixed_build_action_and_original_opaque_response(self):
        self.client.cookies.set('arbitrary','caller')
        result=self.post(headers={'Authorization':'Bearer forged','Next-Action':'caller-chosen'})
        self.assertEqual(result.status_code,200);self.assertEqual(result.content,self.body);self.assertTrue(result.headers['content-type'].startswith('text/x-component'));self.assertEqual(len(self.calls),1)
    def test_schema_csrf_foreign_and_anonymous_never_reach_native(self):
        for body in [{'id':None},{'id':'x','target':'https://evil.example'},{'id':'x'*513}]:self.assertEqual(self.post(body).status_code,400)
        self.assertEqual(self.post(headers={'Origin':'https://evil.example'}).status_code,403)
        self.assertEqual(self.client.post('/gateway/engines/classroom/actions/delete-workspace',json={'id':'x'},headers={'Origin':self.config.authority_origin}).status_code,403)
        self.client.cookies.clear();self.assertEqual(self.client.post('/gateway/engines/classroom/actions/delete-workspace',json={'id':'x'},headers={'Origin':self.config.authority_origin}).status_code,401);self.assertEqual(self.calls,[])
    def test_mismatch_and_native_failure_do_not_downgrade_or_replay(self):
        for status in [401,403]:
            self.status=status;self.assertEqual(self.post().status_code,status)
        self.status=200;self.content_type='text/html';self.assertEqual(self.post().status_code,502)
        self.content_type='text/x-component';self.redirect='/';self.assertEqual(self.post().status_code,502)
        self.redirect=None;self.body=b'x'*65537;self.assertEqual(self.post().status_code,502)
        self.assertEqual(len(self.calls),5)
    def test_absent_manifest_and_mode_fail_closed(self):
        self.app.state.native_actions.config=replace(self.config,openmaic_delete_workspace_action=None)
        self.assertEqual(self.post().status_code,503);self.assertEqual(self.calls,[])
        with self.assertRaises(ValueError):replace(self.config,openmaic_delete_workspace_action='caller').validate()

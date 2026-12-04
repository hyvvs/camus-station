"""Native feature gates stay with the original engine; no private fields projected."""
from dataclasses import replace
from unittest.mock import patch
import unittest
import httpx
from fastapi.testclient import TestClient
import test_identity as fixture
from app import create_app


class NativeAvailabilityTests(unittest.TestCase):
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        self.config=replace(self.config,continuous_frontend=True,deeptutor_sync_login=True,deeptutor_api_origin='http://tutor:8001',openmaic_api_origin='http://classroom:3000')
        self.app=create_app(self.config);self.client=TestClient(self.app,base_url=self.config.authority_origin);self.addCleanup(self.client.close)
        token,_=self.app.state.gateway_sessions.issue(self.config.authority_origin,'synthetic.native.session');self.client.cookies.set(self.config.session_cookie,token)
        self.calls=[];self.persistence=True;self.enabled=True;self.status=200
        self.app.state.native_availability.transport=httpx.MockTransport(self.native)
    def native(self,request):
        self.calls.append(request.url.path);self.assertEqual(request.method,'GET');self.assertEqual(request.url.host,'classroom');self.assertTrue(request.headers['authorization'].startswith('Bearer '));self.assertNotIn('cookie',request.headers)
        if self.status!=200:return httpx.Response(self.status,json={'secret':'never-project-this'})
        if request.url.path=='/api/agent/runtime':return httpx.Response(200,json={'enabled':True,'runtimeEnabled':True,'persistence':self.persistence,'sandboxWorkspace':self.enabled})
        self.fail('No configuration/settings read is allowed')
    def get(self):return self.client.get('/gateway/engines/classroom/availability')
    def test_reads_authoritative_native_gates_and_projects_only_booleans(self):
        response=self.get();self.assertEqual(response.status_code,200);self.assertEqual(response.json(),{'agentRuntime':True,'serverPersistence':True,'sandboxWorkspace':True});self.assertNotIn('never-project-this',response.text)
        self.enabled=False;self.assertFalse(self.get().json()['sandboxWorkspace'])
        self.calls.clear();self.persistence=False;self.enabled=False;self.assertFalse(self.get().json()['sandboxWorkspace']);self.assertEqual(self.calls,['/api/agent/runtime'])
    def test_native_errors_and_invalid_contract_are_not_treated_as_disabled(self):
        for status in [401,403,503,302]:
            self.status=status;response=self.get();self.assertEqual(response.status_code,status if status in {401,403} else 503);self.assertNotIn('never-project-this',response.text)
        self.status=200;self.enabled='true';self.assertEqual(self.get().status_code,503)
    def test_requires_existing_authority_session_and_opt_in(self):
        self.assertEqual(self.client.get('/gateway/engines/classroom/availability',headers={'Host':'tutor.localhost:8080'}).status_code,401)
        self.client.cookies.clear();self.assertEqual(self.get().status_code,401);self.assertEqual(self.calls,[])
        disabled=create_app(replace(self.config,continuous_frontend=False))
        with TestClient(disabled,base_url=self.config.authority_origin) as client:
            token,_=disabled.state.gateway_sessions.issue(self.config.authority_origin);client.cookies.set(self.config.session_cookie,token)
            self.assertEqual(client.get('/gateway/engines/classroom/availability').status_code,404)

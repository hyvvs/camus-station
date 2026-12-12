"""Direct local desktop access with the unchanged native owner boundary."""
from dataclasses import replace
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
import test_identity as fixture
from test_identity import AUTHORITY
from app import create_app
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"native-engine"))
from workspace_route import install_workspace_route

class WorkspaceTests(unittest.TestCase):
    csrf=fixture.IdentityTests.csrf
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        self.config=replace(self.config,local_workspace=True,deeptutor_sync_login=True,deeptutor_api_origin="http://tutor:8001")
        self.app=create_app(self.config);self.shell=TestClient(self.app,base_url=AUTHORITY);self.addCleanup(self.shell.close)
        self.mints=0
        self.app.state.local_workspace.transport=httpx.MockTransport(self.native)
    def native(self,request):
        if request.url.path=="/internal/camus/workspace-session":
            self.mints+=1
            self.assertEqual(request.headers["x-gateway-internal-secret"],self.config.internal_secret)
            return httpx.Response(200,json={"token":"native.synthetic.session","username":self.config.local_username,"userId":"existing-native-owner","expiresAt":2000000000})
        self.assertEqual(request.url.path,"/api/auth/status")
        self.assertEqual(request.headers["authorization"],"Bearer native.synthetic.session")
        return httpx.Response(200,json={"enabled":True,"authenticated":True,"username":self.config.local_username,"is_admin":True})
    def open(self,origin=AUTHORITY,proxy=True,csrf=True):
        headers={"Origin":origin}
        if proxy:headers["X-Gateway-Internal-Secret"]=self.config.internal_secret
        if csrf:headers["X-CSRF-Token"]=self.csrf(self.shell)
        return self.shell.post("/gateway/workspace/open",json={},headers=headers)
    def test_opens_without_account_and_reuses_existing_native_owner(self):
        self.assertEqual(self.shell.get("/gateway/auth/mode").json()["mode"],"local-workspace")
        self.assertEqual(self.open().status_code,200)
        first=self.shell.cookies.get(self.config.session_cookie)
        session=self.shell.get("/gateway/auth/session").json()
        self.assertTrue(session["authenticated"] and session["nativeDeeptutorCredentialProvisioned"])
        self.assertEqual(session["mode"],"local-workspace")
        self.assertEqual(self.open().status_code,200);self.assertEqual(self.mints,1)
        self.assertEqual(first,self.shell.cookies.get(self.config.session_cookie))
        self.assertEqual(self.shell.get("/gateway/connections").status_code,200)
        self.assertNotIn(b"native.synthetic.session",self.app.state.connection_vault.path.read_bytes())
    def test_requires_origin_csrf_and_trusted_loopback_edge(self):
        for arguments in [{"origin":"https://untrusted.example"},{"proxy":False},{"csrf":False}]:
            self.assertEqual(self.open(**arguments).status_code,403)
        self.assertEqual(self.mints,0)
        self.assertFalse(self.shell.get("/gateway/auth/session").json()["authenticated"])
    def test_native_failure_does_not_create_a_workspace_session(self):
        self.app.state.local_workspace.transport=httpx.MockTransport(lambda r:httpx.Response(503))
        self.assertEqual(self.open().status_code,503)
        self.assertFalse(self.shell.get("/gateway/auth/session").json()["authenticated"])
    def test_verified_cached_native_session_survives_an_orphaned_mint_lease(self):
        self.assertEqual(self.open().status_code,200)
        vault=self.app.state.connection_vault
        saved=vault.get(self.config.local_subject,"runtime","native-workspace")
        self.assertTrue(vault.acquire(self.config.local_subject,"workspace-native","synthetic-crashed-worker",seconds=45))
        restarted=create_app(self.config)
        restarted.state.local_workspace.transport=httpx.MockTransport(self.native)
        value=asyncio.run(asyncio.wait_for(restarted.state.local_workspace.native_session(),timeout=.3))
        self.assertEqual(value,saved)
        self.assertEqual(self.mints,1)
        self.assertFalse(vault.acquire(self.config.local_subject,"workspace-native","another-worker"))
    def test_invalid_cached_session_still_needs_the_original_mint_lease(self):
        self.assertEqual(self.open().status_code,200)
        vault=self.app.state.connection_vault
        self.assertTrue(vault.acquire(self.config.local_subject,"workspace-native","synthetic-live-issuer",seconds=45))
        self.app.state.local_workspace.transport=httpx.MockTransport(lambda r:httpx.Response(401))
        with self.assertRaises(TimeoutError):
            asyncio.run(asyncio.wait_for(self.app.state.local_workspace.native_session(),timeout=.3))
        self.assertEqual(self.mints,1)
        self.assertFalse(vault.acquire(self.config.local_subject,"workspace-native","another-worker"))
    def test_password_and_chatgpt_workspace_signin_not_used_in_direct_mode(self):
        self.assertEqual(self.shell.post("/gateway/auth/login",json={}).status_code,409)
        self.assertEqual(self.shell.post("/gateway/auth/logout",json={}).status_code,409)
        self.assertFalse(self.shell.get("/gateway/chatgpt/sign-in/available").json()["available"])
        self.assertEqual(self.shell.post("/gateway/chatgpt/sign-in/start",json={}).status_code,409)
    def test_direct_mode_cannot_start_with_remote_or_https_origins(self):
        for origins in [(AUTHORITY,"https://remote.example"),("https://shell.localhost",)]:
            with self.assertRaises(ValueError):replace(self.config,allowed_origins=origins,authority_origin=origins[0]).validate()
        with self.assertRaises(ValueError):replace(self.config,dev_http=False).validate()
    def test_other_hosts_keep_isolated_sessions(self):
        self.open()
        other=TestClient(self.app,base_url=self.config.target_origins["tutor"]);self.addCleanup(other.close)
        self.assertEqual(other.get("/gateway/connections").status_code,401)

class NativeWorkspaceSeamTests(unittest.TestCase):
    def setUp(self):
        self.native=SimpleNamespace(AUTH_ENABLED=True,POCKETBASE_ENABLED=False,AUTH_USERNAME="existing-owner",TOKEN_EXPIRE_HOURS=24,get_user_info=lambda name:{"id":"preserved-owner-id","role":"admin"},create_token=lambda name,role,id:"unchanged.native.issuer")
        app=FastAPI();install_workspace_route(app,lambda:self.native)
        self.client=TestClient(app,base_url="http://tutor:8001");self.addCleanup(self.client.close)
        self.env=patch.dict(os.environ,{"CAMUS_LOCAL_WORKSPACE":"1","GATEWAY_INTERNAL_SECRET":"synthetic-private-service-secret-32chars"});self.env.start();self.addCleanup(self.env.stop)
    def test_fixed_owner_and_no_password_or_identity_parameters(self):
        headers={"X-Gateway-Internal-Secret":"synthetic-private-service-secret-32chars"}
        response=self.client.post("/internal/camus/workspace-session",headers=headers)
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()["userId"],"preserved-owner-id")
        self.assertEqual(self.client.post("/internal/camus/workspace-session",headers=headers,json={"username":"someone-else"}).status_code,400)
        self.assertEqual(self.client.post("/internal/camus/workspace-session").status_code,404)
    def test_disabled_non_admin_or_remote_host_cannot_mint(self):
        headers={"X-Gateway-Internal-Secret":"synthetic-private-service-secret-32chars"}
        self.native.get_user_info=lambda name:{"id":"other","role":"user"}
        self.assertEqual(self.client.post("/internal/camus/workspace-session",headers=headers).status_code,503)
        self.native.AUTH_ENABLED=False
        self.assertEqual(self.client.post("/internal/camus/workspace-session",headers=headers).status_code,503)
        self.assertEqual(self.client.post("/internal/camus/workspace-session",headers={**headers,"Host":"remote.example"}).status_code,404)

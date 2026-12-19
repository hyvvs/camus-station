"""Explicit owner linking and fresh verified OAuth are required to resume."""
from dataclasses import replace
import json
import time
import unittest
from urllib.parse import parse_qs,urlsplit
import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
import test_identity as fixture
import test_connections as connection_fixture
from test_identity import AUTHORITY
from chatgpt import ISSUER,SCOPES,TOKEN
from chatgpt_login import COOKIE

class LoginTests(unittest.TestCase):
    csrf=fixture.IdentityTests.csrf
    post=connection_fixture.ConnectionApiTests.post
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        sessions=self.app.state.gateway_sessions
        token,_=sessions.issue(AUTHORITY,"synthetic-native-token")
        self.shell.cookies.set(self.config.session_cookie,token,domain="shell.localhost",path="/")
        self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        self.service=self.app.state.chatgpt;self.subject="chatgpt-subject";self.profile_status=200
        self.service.transport=httpx.MockTransport(self.issuer)
        self.app.state.chatgpt_login.config=replace(self.config,deeptutor_api_origin="http://tutor:8001")
        self.app.state.chatgpt_login.transport=httpx.MockTransport(lambda r:httpx.Response(self.profile_status,json={"username":self.config.local_username}))
    def issuer(self,request):
        if request.url.path.endswith("openid-configuration"):return httpx.Response(200,json={"issuer":ISSUER,"jwks_uri":ISSUER+"/keys"})
        if request.url.path=="/keys":return httpx.Response(200,json={"keys":[{**jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key(),as_dict=True),"kid":"key"}]})
        if str(request.url)==TOKEN:
            pending=next(j for j in self.service.jobs.values() if j["phase"]=="exchanging")
            identity=jwt.encode({"iss":ISSUER,"sub":self.subject,"aud":"issued-client","iat":int(time.time()),"exp":int(time.time())+3600,"nonce":pending["nonce"]},self.key,algorithm="RS256",headers={"kid":"key"})
            return httpx.Response(200,json={"access_token":"synthetic-access","refresh_token":"synthetic-refresh","id_token":identity,"token_type":"Bearer","scope":SCOPES,"expires_in":3600})
        self.fail("Unexpected issuer target")
    def callback(self,start):
        query=parse_qs(urlsplit(start["authorizeUrl"]).query)
        response=self.shell.get("/gateway/chatgpt/callback",params={"state":query["state"][0],"client_id":"issued-client","code":"synthetic-code"},headers={"Host":"127.0.0.1:8080"},follow_redirects=False)
        self.assertEqual(response.status_code,303,response.text)
        return response.headers["location"]
    def link(self):
        start=self.post("/chatgpt/start",{}).json();self.callback(start)
        result=self.shell.get("/gateway/chatgpt/status/"+start["attempt"])
        self.assertEqual(result.json()["phase"],"connected");self.assertTrue(self.shell.cookies.get(COOKIE))
        self.assertEqual(self.post("/auth/logout",{}).status_code,200)
        self.assertTrue(all(not a.get("access_token") and not a.get("refresh_token") for a in self.app.state.connection_vault.list(self.config.local_subject,"chatgpt")))
    def test_failed_callback_returns_safe_reason_without_silent_success(self):
        start=self.post("/chatgpt/start",{}).json()
        self.service.transport=httpx.MockTransport(lambda r:httpx.Response(400,json={"error":"invalid_grant","error_description":"synthetic-private-diagnostic"}))
        target=self.callback(start)
        self.assertEqual(parse_qs(urlsplit(target).query),{"chatgpt":["failed"],"reason":["invalid_grant"]})
        self.assertNotIn("synthetic-private",target)
        status=self.shell.get("/gateway/chatgpt/status/"+start["attempt"]).json()
        self.assertEqual(status["phase"],"failed")
        self.assertEqual(self.service.accounts(self.config.local_subject),[])

    def test_unknown_browser_cannot_inherit_local_owner(self):
        self.assertFalse(self.shell.get("/gateway/chatgpt/sign-in/available").json()["available"])
        self.assertEqual(self.post("/chatgpt/sign-in/start",{}).status_code,409)
    def test_fresh_oauth_matches_link_and_one_use_browser_bound_ticket(self):
        self.link();self.assertFalse(self.shell.get("/gateway/auth/session").json()["authenticated"])
        self.assertTrue(self.shell.get("/gateway/chatgpt/sign-in/available").json()["available"])
        start=self.post("/chatgpt/sign-in/start",{}).json()
        self.assertNotIn("id_token_hint",start["authorizeUrl"])
        target=self.callback(start);ticket=parse_qs(urlsplit(target).fragment)["ticket"][0]
        self.assertEqual(urlsplit(target).path,"/gateway/chatgpt/finish")
        response=self.post("/chatgpt/sign-in/finish",{"ticket":ticket});self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(self.shell.get("/gateway/auth/session").json()["nativeDeeptutorCredentialProvisioned"])
        self.assertNotIn("synthetic-native",response.text);self.assertNotIn("synthetic-access",response.text)
        self.assertEqual(self.post("/chatgpt/sign-in/finish",{"ticket":ticket}).status_code,403)
    def test_different_chatgpt_subject_refused_and_no_session_created(self):
        self.link();self.subject="another-subject"
        start=self.post("/chatgpt/sign-in/start",{}).json();target=self.callback(start)
        self.assertEqual(urlsplit(target).path,"/sign-in")
        self.assertFalse(self.shell.get("/gateway/auth/session").json()["authenticated"])
    def test_expired_native_identity_requires_local_reauthorization(self):
        self.link();self.profile_status=401
        start=self.post("/chatgpt/sign-in/start",{}).json();ticket=parse_qs(urlsplit(self.callback(start)).fragment)["ticket"][0]
        response=self.post("/chatgpt/sign-in/finish",{"ticket":ticket});self.assertEqual(response.status_code,401,response.text)
        self.assertFalse(self.shell.get("/gateway/auth/session").json()["authenticated"])
    def test_origin_csrf_and_browser_cookie_binding(self):
        self.link();self.assertEqual(self.post("/chatgpt/sign-in/start",{},False).status_code,403)
        start=self.post("/chatgpt/sign-in/start",{}).json();ticket=parse_qs(urlsplit(self.callback(start)).fragment)["ticket"][0]
        self.shell.cookies.delete(COOKIE,domain="shell.localhost",path="/gateway/chatgpt")
        self.assertEqual(self.post("/chatgpt/sign-in/finish",{"ticket":ticket}).status_code,403)
    def test_logout_cancels_inflight_connection(self):
        start=self.post("/chatgpt/start",{}).json();self.post("/auth/logout",{})
        self.callback(start);self.assertFalse(self.service.accounts(self.config.local_subject))

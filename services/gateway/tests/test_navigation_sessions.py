"""Warm navigation reuses verified sessions; cold/revoked/invalid ones retain SSO."""
import asyncio
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
import test_identity as fixtures
from app import create_app
from identity import deeptutor_session_valid, SESSION_SECONDS

class NavigationSessionsTests(TestCase):
    def setUp(self):
        self.fixture = fixtures.IdentityTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.config = replace(self.fixture.config, deeptutor_sync_login=True, deeptutor_api_origin="http://127.0.0.1:8001")
        self.app = create_app(self.config)
        self.native = "synthetic.native.navigation"
        self.clients = {target:TestClient(self.app, base_url=origin) for target,origin in self.config.target_origins.items()}
        for client in self.clients.values():self.addCleanup(client.close)

    def issue(self, target, native=True):
        sessions=self.app.state.gateway_sessions
        token,_=sessions.issue(self.config.target_origins[target], self.native if native else None)
        client=self.clients[target];client.cookies.set(self.config.session_cookie,token)
        if target=="tutor" and native:client.cookies.set("dt_token",self.native)
        return sessions.principal(token,self.config.target_origins[target])

    def start(self,target,dest="home"):
        return self.clients[target].get("/gateway/auth/sso/start",params={"target":target,"dest":dest},follow_redirects=False)

    def test_classroom_warm_navigation_reuses_cookie_and_does_not_create_exchange(self):
        self.issue("classroom")
        with patch.object(self.app.state.gateway_sessions,"create_sso_state",side_effect=AssertionError("Unexpected handoff")):
            response=self.start("classroom","settings-general")
        self.assertEqual(response.status_code,303);self.assertEqual(response.headers["location"],"/#settings/general")
        self.assertNotIn("set-cookie",response.headers)

    def test_tutor_warm_navigation_requires_matching_cookie_and_native_verification(self):
        self.issue("tutor")
        with patch("app.deeptutor_session_valid",return_value=True) as verify:
            response=self.start("tutor","chat/public-test-session")
        verify.assert_awaited_once_with(self.config.deeptutor_api_origin,self.config.local_username,self.native)
        self.assertEqual(response.headers["location"],"/chat/public-test-session?dt_workspace=")
        self.assertNotIn("set-cookie",response.headers)

    def test_missing_or_different_native_cookie_keeps_original_sso(self):
        self.issue("tutor")
        for cookie in [None,"synthetic.other.owner"]:
            self.clients['tutor'].cookies.delete('dt_token')
            if cookie:self.clients['tutor'].cookies.set('dt_token',cookie)
            with patch("app.deeptutor_session_valid",side_effect=AssertionError("Unmatched cookie was probed")):
                response=self.start("tutor","chat")
            self.assertTrue(response.headers['location'].startswith(fixtures.AUTHORITY+'/gateway/auth/sso/authorize?'))

    def test_cold_expired_revoked_or_wrong_host_sessions_cannot_skip_sso(self):
        for target in ['tutor','classroom']:
            self.assertIn('/gateway/auth/sso/authorize?',self.start(target).headers['location'])
            principal=self.issue(target)
            self.app.state.gateway_sessions.revoke_session(principal)
            self.assertIn('/gateway/auth/sso/authorize?',self.start(target).headers['location'])
            principal=self.issue(target)
            import time
            future=time.time()+SESSION_SECONDS+1
            with patch('identity.time.time',return_value=future):
                self.assertIn('/gateway/auth/sso/authorize?',self.start(target).headers['location'])
        other,_=self.app.state.gateway_sessions.issue(fixtures.AUTHORITY,self.native)
        self.clients['classroom'].cookies.set(self.config.session_cookie,other)
        self.assertIn('/gateway/auth/sso/authorize?',self.start('classroom').headers['location'])

    def test_failed_or_racing_native_verification_does_not_skip_sso(self):
        principal=self.issue('tutor')
        with patch('app.deeptutor_session_valid',return_value=False):
            self.assertIn('/gateway/auth/sso/authorize?',self.start('tutor').headers['location'])
        async def revoke(*args):
            self.app.state.gateway_sessions.revoke_session(principal);return True
        with patch('app.deeptutor_session_valid',side_effect=revoke):
            self.assertIn('/gateway/auth/sso/authorize?',self.start('tutor').headers['location'])

    def test_allowlisted_destinations_and_target_origin_still_apply_when_warm(self):
        self.issue('classroom')
        self.assertEqual(self.start('classroom','https://evil.invalid').status_code,400)
        self.assertEqual(self.clients['classroom'].get('/gateway/auth/sso/start?target=tutor',follow_redirects=False).status_code,400)

    def test_native_authoritative_status_is_strict_without_login_or_token_minting(self):
        original=httpx.AsyncClient
        valid={'enabled':True,'authenticated':True,'username':self.config.local_username,'is_admin':True}
        for status,data in [(200,valid),(401,valid),(302,valid),(200,{**valid,'enabled':False}),(200,{**valid,'authenticated':False}),(200,{**valid,'username':'another-owner'}),(200,{**valid,'is_admin':False}),(200,[])]:
            async def handler(request):
                self.assertEqual(request.method,'GET');self.assertEqual(request.url.path,'/api/auth/status')
                self.assertEqual(request.headers['authorization'],'Bearer '+self.native)
                return httpx.Response(status,json=data)
            with self.subTest(status=status,data=data),patch('identity.httpx.AsyncClient',side_effect=lambda *a,**kw:original(*a,transport=httpx.MockTransport(handler),**kw)):
                self.assertEqual(asyncio.run(deeptutor_session_valid(self.config.deeptutor_api_origin,self.config.local_username,self.native)),status==200 and data==valid)
        async def unavailable(request):raise httpx.ConnectError('synthetic unavailable')
        with patch('identity.httpx.AsyncClient',side_effect=lambda *a,**kw:original(*a,transport=httpx.MockTransport(unavailable),**kw)):
            self.assertFalse(asyncio.run(deeptutor_session_valid(self.config.deeptutor_api_origin,self.config.local_username,self.native)))

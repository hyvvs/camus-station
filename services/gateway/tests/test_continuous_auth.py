"""Credential/host/CSRF/revocation boundaries for the persistent frontend edge."""
from dataclasses import replace
from unittest.mock import patch
from fastapi.testclient import TestClient
import unittest
import test_identity as fixture
from app import create_app
from continuous_auth import native_request_path
from identity import SESSION_SECONDS


class ContinuousAuthTests(unittest.TestCase):
    def setUp(self):
        fixture.IdentityTests.setUp(self)
        self.config = replace(self.config, continuous_frontend=True, deeptutor_sync_login=True, deeptutor_api_origin='http://tutor:8001')
        self.app = create_app(self.config)
        self.client = TestClient(self.app, base_url=self.config.authority_origin)
        self.addCleanup(self.client.close)
        self.native = 'synthetic.original.native.session'
        self.token, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin, self.native)
        self.client.cookies.set(self.config.session_cookie, self.token)
        self.valid = patch('continuous_auth.deeptutor_session_valid', return_value=True)
        self.proof = self.valid.start(); self.addCleanup(self.valid.stop)

    def authorize(self, target='tutor', method='GET', uri=None, **extra):
        headers = {'X-Gateway-Internal-Secret': self.config.internal_secret, 'X-Forwarded-Method': method, 'X-Forwarded-Uri': uri or ('/native/tutor/api/sessions' if target == 'tutor' else '/api/stages'), **extra}
        return self.client.get('/gateway/auth/native/' + target, headers=headers)

    def test_tutor_uses_original_native_token_and_never_caller_authorization(self):
        result = self.authorize(Authorization='Bearer forged')
        self.assertEqual(result.status_code, 204)
        self.assertEqual(result.headers['Authorization'], 'Bearer ' + self.native)
        self.assertEqual(result.headers['cookie'], 'dt_token=' + self.native)
        self.assertEqual(result.content, b'')
        self.assertIn('no-store', result.headers['cache-control'])
        self.proof.assert_awaited_once_with(self.config.deeptutor_api_origin, self.config.local_username, self.native)

    def test_classroom_uses_original_signed_owner_assertion(self):
        import jwt
        result = self.authorize('classroom', Authorization='Bearer forged')
        self.assertEqual(result.status_code, 204)
        claims = jwt.decode(result.headers['authorization'].removeprefix('Bearer '), self.app.state.gateway_assertions.private_key.public_key(), algorithms=['RS256'], audience='openmaic', issuer=self.config.issuer)
        self.assertEqual(claims['sub'], self.config.local_subject)
        self.proof.assert_not_awaited()

    def test_disabled_missing_proxy_wrong_host_and_target_fail_closed(self):
        for extra in [{'X-Gateway-Internal-Secret': ''}, {'X-Gateway-Internal-Secret': 'forged'}, {'Host': 'tutor.localhost:8080'}, {'Host': 'untrusted.invalid'}]:
            self.assertEqual(self.authorize(**extra).status_code, 403)
        self.assertEqual(self.authorize('unknown').status_code, 404)
        disabled = create_app(replace(self.config, continuous_frontend=False))
        with TestClient(disabled, base_url=self.config.authority_origin) as client:
            self.assertEqual(client.get('/gateway/auth/native/tutor').status_code, 404)

    def test_post_requires_actual_same_origin_and_cross_site_get_is_denied(self):
        for extra in [{}, {'Origin': 'http://other.localhost:8080'}, {'Origin': 'null'}, {'Origin': self.config.authority_origin, 'Sec-Fetch-Site': 'same-site'}]:
            self.assertEqual(self.authorize(method='POST', **extra).status_code, 403)
        self.assertEqual(self.authorize(method='POST', Origin=self.config.authority_origin, **{'Sec-Fetch-Site': 'same-origin'}).status_code, 204)
        self.assertEqual(self.authorize(**{'Sec-Fetch-Site': 'cross-site'}).status_code, 403)
        self.assertEqual(self.authorize(Origin='https://untrusted.invalid').status_code, 403)

    def test_scope_and_private_path_confusion_are_denied(self):
        for path in ['/api/sessions', '/native/tutor/internal/camus/workspace-session', '/native/tutor/api/../internal', '/native/tutor/api/%252e%252e/internal', '/native/tutor/api/%5cinternal', '//evil.invalid/api', '/native/tutor/api//settings']:
            self.assertEqual(self.authorize(uri=path).status_code, 403, path)
        for method in ['', 'TRACE', 'CONNECT']:
            self.assertEqual(self.authorize(method=method).status_code, 403)
        self.assertEqual(self.authorize('classroom', uri='/native/tutor/api/settings').status_code, 403)
        self.assertTrue(native_request_path('/native/tutor/api/files/a%20b.pdf?dt_workspace=study', 'tutor'))
        for query in ['token=forged', 't%6fken=forged', 'token=']:
            self.assertEqual(self.authorize(uri='/native/tutor/ws?'+query).status_code,403)
            self.assertEqual(self.authorize(uri='/native/tutor/%77s?'+query).status_code,403)

    def test_original_file_library_uses_same_private_edge_and_scope(self):
        for prefix in ('library','outputs','attachments','workspace-items'):
            self.assertEqual(self.authorize(uri='/native/tutor/files/'+prefix+'/missing?dt_workspace=study').status_code,204)
        uri='/native/tutor/files/library/file-id/download?dt_workspace=study'
        self.assertEqual(self.authorize(uri=uri).status_code,204)
        self.assertEqual(self.authorize(uri='/native/tutor/files/library/',method='POST',Origin=self.config.authority_origin).status_code,204)
        self.assertEqual(self.authorize(uri='/native/tutor/files/library/',method='POST').status_code,403)
        self.assertEqual(self.authorize(uri=uri,**{'Sec-Fetch-Site':'cross-site'}).status_code,403)
        for path in ['/native/tutor/files/other','/native/tutor/files/library-extra/id','/native/tutor/files/library/%252e%252e/internal','/native/tutor/files/library/../private']:
            self.assertEqual(self.authorize(uri=path).status_code,403)
        self.assertEqual(self.authorize('classroom',uri=uri).status_code,403)

    def test_missing_expired_revoked_or_different_host_session_is_denied(self):
        sessions = self.app.state.gateway_sessions
        foreign, _ = sessions.issue(self.config.target_origins['tutor'], self.native)
        for value in ['', 'forged', foreign]:
            self.client.cookies.set(self.config.session_cookie, value)
            self.assertEqual(self.authorize().status_code, 401)
        self.client.cookies.set(self.config.session_cookie, self.token)
        import time
        with patch('identity.time.time', return_value=time.time() + SESSION_SECONDS + 1):
            self.assertEqual(self.authorize().status_code, 401)
        principal = sessions.principal(self.token, self.config.authority_origin)
        sessions.revoke_session(principal)
        self.assertEqual(self.authorize().status_code, 401)

    def test_native_unavailable_missing_token_and_revocation_during_probe_are_denied(self):
        with patch('continuous_auth.deeptutor_session_valid', return_value=False):
            self.assertEqual(self.authorize().status_code, 401)
        no_native, _ = self.app.state.gateway_sessions.issue(self.config.authority_origin)
        self.client.cookies.set(self.config.session_cookie, no_native)
        self.assertEqual(self.authorize().status_code, 401)
        self.client.cookies.set(self.config.session_cookie, self.token)
        async def revoke(*args):
            sessions = self.app.state.gateway_sessions
            sessions.revoke_session(sessions.principal(self.token, self.config.authority_origin))
            return True
        with patch('continuous_auth.deeptutor_session_valid', side_effect=revoke):
            self.assertEqual(self.authorize().status_code, 401)

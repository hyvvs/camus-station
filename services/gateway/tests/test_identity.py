"""Synthetic isolated local identity fixtures; never uses real credentials."""

from __future__ import annotations

import asyncio
from base64 import urlsafe_b64encode
from dataclasses import replace
import json
from pathlib import Path
import re
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import uvicorn
from fastapi import Depends
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import create_app, require_gateway_session, require_gateway_csrf
from identity import (
    GatewayConfig, GatewaySessions, OpenMaicAssertions,
    deeptutor_native_login, deeptutor_native_status, hash_password, verify_password,
)


PASSWORD = "synthetic-test-password-not-real"
AUTHORITY = "http://shell.localhost:8080"
TUTOR = "http://tutor.localhost:8080"
CLASSROOM = "http://classroom.localhost:8080"
PATH = "/gateway/auth"


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.key_file = self.root / "synthetic-test-only.pem"
        self.key_file.write_bytes(private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
        self.config = GatewayConfig(
            allowed_origins=(AUTHORITY, TUTOR, CLASSROOM),
            authority_origin=AUTHORITY,
            local_username="local-test-admin",
            local_subject="test-owner-001",
            password_verifier=hash_password(PASSWORD, salt=b"fixture-salt-123"),
            session_secret=b"synthetic-only-unit-test-secret-key-32bytes-extra",
            state_dir=self.root / "private-store",
            internal_secret="synthetic-only-local-caddy-internal-secret-64chars",
            issuer=AUTHORITY + "/gateway/auth",
            signing_key_file=self.key_file,
            deeptutor_api_origin=None,
            deeptutor_sync_login=False,
            dev_http=True,
        )
        self.app = create_app(self.config)
        self.shell = TestClient(self.app, base_url=AUTHORITY)
        self.tutor = TestClient(self.app, base_url=TUTOR)
        self.classroom = TestClient(self.app, base_url=CLASSROOM)
        for client in (self.shell, self.tutor, self.classroom):
            self.addCleanup(client.close)

    def csrf(self, client=None):
        client = client or self.shell
        result = client.get(PATH + "/csrf")
        self.assertEqual(result.status_code, 200)
        return result.json()["csrfToken"]

    def login(self, client=None, *, password=PASSWORD, username="local-test-admin"):
        client = client or self.shell
        csrf = self.csrf(client)
        return client.post(
            PATH + "/login",
            json={"username": username, "password": password},
            headers={"Origin": str(client.base_url).rstrip("/"),
                     "X-CSRF-Token": csrf},
        )

    def sso(self, target, client, dest="home"):
        start = client.get(
            PATH + "/sso/start?target=" + target + "&dest=" + dest,
            follow_redirects=False,
        )
        self.assertEqual(start.status_code, 303)
        self.assertEqual(urlsplit(start.headers["location"]).netloc, "shell.localhost:8080")
        authorized = self.shell.get(start.headers["location"], follow_redirects=False)
        self.assertEqual(authorized.status_code, 303)
        self.assertEqual(urlsplit(authorized.headers["location"]).netloc, target + ".localhost:8080")
        finished = self.sso_finish(client, authorized.headers["location"])
        self.assertEqual(finished.status_code, 200)
        return finished

    def sso_finish(self, client, location):
        url = urlsplit(location)
        fragment = parse_qs(url.fragment)
        self.assertEqual(url.query, "")  # No bearer codes in HTTP access logs.
        self.assertIn("code", fragment)
        self.assertIn("state", fragment)
        page = client.get(url._replace(fragment="").geturl(), follow_redirects=False)
        self.assertEqual(page.status_code, 200)
        self.assertIn("script-src 'nonce-", page.headers["content-security-policy"])
        match = re.search(r'<script nonce="([^"]+)">', page.text)
        self.assertIsNotNone(match, "callback script must use an actual CSP nonce")
        self.assertIn("script-src 'nonce-" + match.group(1) + "'", page.headers["content-security-policy"])
        self.assertNotIn(fragment["code"][0], page.text)
        return client.post(
            PATH + "/sso/consume",
            json={"code": fragment["code"][0], "state": fragment["state"][0]},
            headers={"Origin": str(client.base_url).rstrip("/")},
        )

    def test_fail_closed_configuration_and_password_hash(self):
        self.assertTrue(verify_password(PASSWORD, self.config.password_verifier))
        self.assertFalse(verify_password("incorrect", self.config.password_verifier))
        for changes in (
            {"session_secret": b"short"},
            {"password_verifier": "password-plaintext"},
            {"local_username": ""},
            {"local_subject": ".."},
            {"authority_origin": "http://bad.localhost:8080"},
            {"internal_secret": "weak"},
            {"deeptutor_sync_login": True},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(self.config, **changes).validate()
        with self.assertRaises(ValueError):
            GatewayConfig.from_env({})
        prod = replace(
            self.config, dev_http=False,
            allowed_origins=("https://shell.example.test",),
            authority_origin="https://shell.example.test",
            issuer="https://shell.example.test/gateway/auth",
        )
        prod.validate()
        self.assertEqual(prod.session_cookie, "__Host-merge_sid")
        self.assertTrue(prod.secure_cookies)
        # Exact private Docker service DNS is separately allowed; arbitrary
        # plaintext remote URLs remain forbidden for credential forwarding.
        replace(prod, deeptutor_api_origin="http://tutor:8001", deeptutor_sync_login=True).validate()
        replace(prod, deeptutor_api_origin="http://tutor-core-api:8001", deeptutor_sync_login=True).validate()
        with self.assertRaises(ValueError):
            replace(prod, deeptutor_api_origin="http://external.invalid:8001").validate()
        with self.assertRaises(ValueError):
            replace(prod, deeptutor_api_origin="http://tutor:8002").validate()
        with self.assertRaises(ValueError):
            replace(prod, deeptutor_api_origin="http://tutor-core-api:8002").validate()
        configured = GatewayConfig.from_env({
            "GATEWAY_DEV_HTTP": "1",
            "GATEWAY_ALLOWED_ORIGINS": ",".join(self.config.allowed_origins),
            "GATEWAY_AUTHORITY_ORIGIN": self.config.authority_origin,
            "GATEWAY_LOCAL_USERNAME": self.config.local_username,
            "GATEWAY_LOCAL_SUBJECT": self.config.local_subject,
            "GATEWAY_LOCAL_PASSWORD_SCRYPT": self.config.password_verifier,
            "GATEWAY_SESSION_SECRET": urlsafe_b64encode(self.config.session_secret).decode().rstrip("="),
            "GATEWAY_INTERNAL_SECRET": self.config.internal_secret,
            "GATEWAY_STATE_DIR": str(self.config.state_dir),
            "GATEWAY_ISSUER": self.config.issuer,
            "GATEWAY_DEEPTUTOR_API_URL": "http://tutor-core-api:8001",
            "GATEWAY_DEEPTUTOR_SYNC_LOGIN": "1",
        })
        self.assertEqual(configured.deeptutor_api_origin, "http://tutor-core-api:8001")
        self.assertTrue(configured.deeptutor_sync_login)

    def test_production_cookies_are_secure_host_only_prefixes(self):
        prod = replace(
            self.config,
            dev_http=False,
            allowed_origins=("https://shell.example.test",),
            authority_origin="https://shell.example.test",
            issuer="https://shell.example.test/gateway/auth",
        )
        instance = create_app(prod)
        with TestClient(instance, base_url="https://shell.example.test") as client:
            csrf = client.get(PATH + "/csrf")
            self.assertEqual(csrf.status_code, 200)
            self.assertIn("__Host-merge_csrf", csrf.headers["set-cookie"])
            self.assertIn("Secure", csrf.headers["set-cookie"])
            token = csrf.json()["csrfToken"]
            logged = client.post(
                PATH + "/login",
                json={"username": "local-test-admin", "password": PASSWORD},
                headers={"Origin": "https://shell.example.test", "X-CSRF-Token": token},
            )
            self.assertEqual(logged.status_code, 200)
            cookie = logged.headers["set-cookie"]
            self.assertIn("__Host-merge_sid=", cookie)
            self.assertIn("Secure", cookie)
            self.assertIn("HttpOnly", cookie)
            self.assertIn("Path=/", cookie)
            self.assertNotIn("domain=", cookie.lower())
            self.assertTrue(client.get(PATH + "/session").json()["authenticated"])

    def test_trusted_chat_dependencies_require_session_and_write_csrf(self):
        @self.app.get("/test-internal/read")
        def scoped_read(principal=Depends(require_gateway_session)):
            return {"ownerId": principal.owner_id}

        @self.app.post("/test-internal/write")
        def scoped_write(principal=Depends(require_gateway_csrf)):
            return {"ownerId": principal.owner_id}

        self.assertEqual(self.shell.get("/test-internal/read").status_code, 401)
        logged = self.login()
        self.assertEqual(logged.status_code, 200)
        self.assertEqual(
            self.shell.get("/test-internal/read").json()["ownerId"], self.config.local_subject
        )
        self.assertEqual(
            self.shell.post("/test-internal/write", headers={"Origin": AUTHORITY}).status_code, 403
        )
        self.assertEqual(
            self.shell.post(
                "/test-internal/write",
                headers={"Origin": AUTHORITY, "X-CSRF-Token": logged.json()["csrfToken"]},
            ).status_code, 200
        )
        self.assertEqual(
            self.classroom.get("/test-internal/read").status_code, 401
        )

    def test_health_is_minimal_and_other_routes_need_valid_host(self):
        health = self.shell.get("/gateway/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["publicDeploymentApproved"], False)
        self.assertIn("no-store", health.headers["cache-control"])
        self.assertEqual(health.headers["x-frame-options"], "DENY")
        self.assertEqual(self.shell.get(PATH + "/session", headers={
            "Host": "untrusted.invalid"
        }).status_code, 403)
        self.assertEqual(self.shell.get("/docs").status_code, 404)
        self.assertEqual(self.shell.get("/openapi.json").status_code, 404)
        self.assertEqual(
            self.shell.get(PATH + "/jwks", headers={"Host": "gateway:8000"}).status_code, 200
        )

    def test_internal_verify_needs_secret_and_host_specific_session(self):
        self.assertEqual(
            self.shell.get(PATH + "/verify", headers={
                "X-Gateway-Internal-Secret": self.config.internal_secret,
            }).status_code, 401
        )
        self.login()
        self.assertEqual(self.shell.get(PATH + "/verify").status_code, 403)
        self.assertEqual(
            self.shell.get(PATH + "/verify", headers={"X-Gateway-Internal-Secret": "wrong"}).status_code,
            403,
        )
        self.assertEqual(
            self.shell.get(PATH + "/verify", headers={
                "X-Gateway-Internal-Secret": self.config.internal_secret,
            }).status_code, 204
        )
        self.assertEqual(
            self.tutor.get(PATH + "/verify", headers={
                "X-Gateway-Internal-Secret": self.config.internal_secret,
            }).status_code, 401
        )

    def test_actual_loopback_uvicorn_http_login_session_logout_smoke(self):
        """Real TCP/HTTP smoke, not only in-process FastAPI TestClient."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(
            self.app, host="127.0.0.1", port=port,
            access_log=False, log_level="critical", lifespan="off",
        ))
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        base_url = f"http://127.0.0.1:{port}"
        headers = {"Host": "shell.localhost:8080"}
        try:
            with httpx.Client(base_url=base_url, timeout=2.0, trust_env=False) as client:
                for _ in range(80):
                    try:
                        if client.get("/gateway/health", headers=headers).status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.04)
                else:
                    self.fail("loopback-only Uvicorn did not become ready")
                jwks = client.get(PATH + "/jwks", headers={"Host": "gateway:8000"})
                self.assertEqual(jwks.status_code, 200)
                self.assertEqual(jwks.json()["keys"][0]["kty"], "RSA")
                self.assertNotIn("d", jwks.json()["keys"][0])
                self.assertEqual(
                    client.get(PATH + "/session", headers={"Host": "gateway:8000"}).status_code,
                    403,
                )
                csrf_response = client.get(PATH + "/csrf", headers=headers)
                self.assertEqual(csrf_response.status_code, 200)
                csrf = csrf_response.json()["csrfToken"]
                login = client.post(
                    PATH + "/login",
                    json={"username": "local-test-admin", "password": PASSWORD},
                    headers={**headers, "Origin": AUTHORITY, "X-CSRF-Token": csrf},
                )
                self.assertEqual(login.status_code, 200, login.text)
                self.assertTrue(client.get(PATH + "/session", headers=headers).json()["authenticated"])
                self.assertEqual(
                    client.get(PATH + "/session", headers={"Host": "gateway:8000"}).status_code,
                    403,
                )
                logout = client.post(
                    PATH + "/logout",
                    headers={**headers, "Origin": AUTHORITY,
                             "X-CSRF-Token": login.json()["csrfToken"]},
                )
                self.assertEqual(logout.status_code, 200)
                self.assertFalse(client.get(PATH + "/session", headers=headers).json()["authenticated"])
        finally:
            server.should_exit = True
            worker.join(timeout=5)
        self.assertFalse(worker.is_alive(), "test Uvicorn server must stop")

    def test_csrf_origin_and_invalid_login_are_rejected(self):
        no_csrf = self.shell.post(
            PATH + "/login",
            json={"username": "local-test-admin", "password": PASSWORD},
            headers={"Origin": AUTHORITY},
        )
        self.assertEqual(no_csrf.status_code, 403)
        csrf = self.csrf()
        wrong_origin = self.shell.post(
            PATH + "/login", json={"username": "local-test-admin", "password": PASSWORD},
            headers={"Origin": "http://evil.invalid", "X-CSRF-Token": csrf},
        )
        self.assertEqual(wrong_origin.status_code, 403)
        no_origin = self.shell.post(
            PATH + "/login", json={"username": "local-test-admin", "password": PASSWORD},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(no_origin.status_code, 403)
        wrong_csrf = self.shell.post(
            PATH + "/login", json={"username": "local-test-admin", "password": PASSWORD},
            headers={"Origin": AUTHORITY, "X-CSRF-Token": "a" * 43},
        )
        self.assertEqual(wrong_csrf.status_code, 403)
        wrong_password = self.login(password="wrong-but-safe")
        self.assertEqual(wrong_password.status_code, 401)
        self.assertNotIn("wrong-but-safe", wrong_password.text)
        self.assertFalse(self.shell.get(PATH + "/session").json()["authenticated"])

    def test_body_limit_and_json_type_do_not_echo_password(self):
        csrf = self.csrf()
        wrong_type = self.shell.post(
            PATH + "/login", content=b"plain-text-secret",
            headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf, "Content-Type": "text/plain"},
        )
        self.assertEqual(wrong_type.status_code, 415)
        bad_json = self.shell.post(
            PATH + "/login", content=b"{hidden-secret:",
            headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf, "Content-Type": "application/json"},
        )
        self.assertEqual(bad_json.status_code, 400)
        self.assertNotIn("hidden-secret", bad_json.text)
        large = self.shell.post(
            PATH + "/login", json={"username": "x", "password": "x" * 6000},
            headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf},
        )
        self.assertEqual(large.status_code, 413)

    def test_success_session_cookie_is_host_only_and_not_in_body(self):
        logged = self.login()
        self.assertEqual(logged.status_code, 200, logged.text)
        self.assertTrue(logged.json()["authenticated"])
        self.assertEqual(logged.json()["ownerId"], self.config.local_subject)
        self.assertFalse(logged.json()["nativeDeeptutorCredentialProvisioned"])
        self.assertNotIn("merge_sid_dev", logged.text)
        cookie = logged.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=lax", cookie)
        self.assertNotIn("domain=", cookie.lower())
        self.assertNotIn("Secure", cookie)
        self.assertEqual(self.shell.get(PATH + "/session").json()["authenticated"], True)
        self.assertFalse(self.classroom.get(PATH + "/session").json()["authenticated"])
        self.assertFalse(self.tutor.get(PATH + "/session").json()["authenticated"])
        self.assertNotIn("Set-Cookie", self.shell.get(PATH + "/session").headers)

    def test_csrf_reads_do_not_invalidate_an_inflight_settings_write(self):
        self.login()
        first=self.csrf();second=self.csrf()
        self.assertEqual(first,second,"Another panel reading CSRF must not invalidate an in-flight write")
        accepted=self.shell.post(PATH+"/logout",headers={"Origin":AUTHORITY,"X-CSRF-Token":first})
        self.assertEqual(accepted.status_code,200)
        self.assertEqual(self.shell.post(PATH+"/logout",headers={"Origin":AUTHORITY,"X-CSRF-Token":first}).status_code,401)

    def test_csrf_reads_replace_a_tampered_cookie_and_keep_session_origin_checks(self):
        self.login();old=self.csrf()
        cookie=self.config.csrf_cookie
        for item in list(self.shell.cookies.jar):
            if item.name==cookie:self.shell.cookies.delete(cookie,domain=item.domain,path=item.path)
        self.shell.cookies.set(cookie,"x"*43,domain="shell.localhost",path="/")
        renewed=self.csrf();self.assertNotEqual(renewed,old);self.assertNotEqual(renewed,"x"*43)
        for origin,token in [(AUTHORITY,old),(TUTOR,renewed)]:
            self.assertEqual(self.shell.post(PATH+"/logout",headers={"Origin":origin,"X-CSRF-Token":token}).status_code,403)
        self.assertEqual(self.shell.post(PATH+"/logout",headers={"Origin":AUTHORITY,"X-CSRF-Token":renewed}).status_code,200)

    def test_authenticated_logout_requires_rotated_csrf_and_revokes_sessions(self):
        logged = self.login()
        self.assertEqual(logged.status_code, 200)
        csrf = logged.json()["csrfToken"]
        denied = self.shell.post(PATH + "/logout", headers={"Origin": AUTHORITY})
        self.assertEqual(denied.status_code, 403)
        old = self.shell.post(
            PATH + "/logout", headers={"Origin": AUTHORITY, "X-CSRF-Token": "a" * 43}
        )
        self.assertEqual(old.status_code, 403)
        self.assertTrue(self.shell.get(PATH + "/session").json()["authenticated"])
        status = self.shell.post(
            PATH + "/logout", headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf}
        )
        self.assertEqual(status.status_code, 200)
        self.assertTrue(status.json()["gatewaySessionsRevoked"])
        self.assertFalse(status.json()["upstreamNativeLogoutVerified"])
        self.assertFalse(self.shell.get(PATH + "/session").json()["authenticated"])
        self.assertIn("Max-Age=0", status.headers["set-cookie"])

    def test_rate_limit_blocks_repeated_bad_password_even_if_correct_later(self):
        for attempt in range(5):
            with self.subTest(attempt=attempt):
                self.assertEqual(self.login(password="wrong").status_code, 401)
        self.assertEqual(self.login(password=PASSWORD).status_code, 429)
        self.assertFalse(self.shell.get(PATH + "/session").json()["authenticated"])

    def test_sso_requires_authority_session_and_state_cookie(self):
        self.assertEqual(
            self.tutor.get(PATH + "/sso/start?target=tutor").status_code, 503
        )
        start = self.classroom.get(PATH + "/sso/start?target=classroom", follow_redirects=False)
        self.assertEqual(start.status_code, 303)
        self.assertEqual(self.shell.get(start.headers["location"], follow_redirects=False).status_code, 401)
        self.assertEqual(self.tutor.get(PATH + "/sso/start?target=classroom").status_code, 400)
        self.assertEqual(self.shell.get(PATH + "/sso/start?target=tutor").status_code, 400)
        self.assertEqual(
            self.classroom.get(PATH + "/sso/start?target=classroom&dest=https://evil.invalid").status_code, 400
        )

        self.login()
        tampered_location = start.headers["location"].replace("dest=home", "dest=settings")
        self.assertEqual(
            self.shell.get(tampered_location, follow_redirects=False).status_code, 400
        )
        authorized = self.shell.get(start.headers["location"], follow_redirects=False)
        self.assertEqual(authorized.status_code, 303)
        fragments = parse_qs(urlsplit(authorized.headers["location"]).fragment)
        data = {"code": fragments["code"][0], "state": fragments["state"][0]}
        forged = self.tutor.post(
            PATH + "/sso/consume", json=data, headers={"Origin": TUTOR},
        )
        self.assertEqual(forged.status_code, 403)
        state_cookie_mismatch = self.classroom.post(
            PATH + "/sso/consume",
            json={**data, "state": "stolen" + data["state"]},
            headers={"Origin": CLASSROOM},
        )
        self.assertEqual(state_cookie_mismatch.status_code, 403)
        self.assertEqual(
            self.classroom.post(PATH + "/sso/consume", json=data, headers={"Origin": "http://evil.invalid"}).status_code,
            403,
        )
        valid = self.sso_finish(self.classroom, authorized.headers["location"])
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(self.classroom.get(PATH + "/session").json()["authenticated"], True)
        self.assertEqual(
            self.classroom.post(PATH + "/sso/consume", json=data, headers={"Origin": CLASSROOM}).status_code, 403
        )

    def test_sso_sets_separate_host_only_cookie_for_classroom(self):
        self.login()
        result = self.sso("classroom", self.classroom)
        self.assertEqual(result.json()["target"], "classroom")
        self.assertEqual(result.json()["navigateTo"], "/")
        self.assertTrue(self.classroom.get(PATH + "/session").json()["authenticated"])
        self.assertFalse(self.tutor.get(PATH + "/session").json()["authenticated"])
        self.assertTrue(self.shell.get(PATH + "/session").json()["authenticated"])
        self.assertNotIn("dt_token", result.headers["set-cookie"])
        # Logout on one host revokes EVERY gateway session, even other hosts.
        csrf = self.csrf(self.classroom)
        result = self.classroom.post(
            PATH + "/logout", headers={"Origin": CLASSROOM, "X-CSRF-Token": csrf}
        )
        self.assertEqual(result.status_code, 200)
        self.assertFalse(self.shell.get(PATH + "/session").json()["authenticated"])
        self.assertFalse(self.classroom.get(PATH + "/session").json()["authenticated"])

    def test_openmaic_assertion_requires_internal_key_and_classroom_session(self):
        self.login()
        missing = self.shell.get(PATH + "/openmaic/assertion", headers={
            "X-Gateway-Internal-Secret": self.config.internal_secret
        })
        self.assertEqual(missing.status_code, 403)
        missing = self.classroom.get(PATH + "/openmaic/assertion", headers={
            "X-Gateway-Internal-Secret": self.config.internal_secret
        })
        self.assertEqual(missing.status_code, 401)
        self.sso("classroom", self.classroom)
        self.assertEqual(self.classroom.get(PATH + "/openmaic/assertion").status_code, 403)
        self.assertEqual(self.classroom.get(PATH + "/openmaic/assertion", headers={
            "X-Gateway-Internal-Secret": "wrong"
        }).status_code, 403)
        authorized = self.classroom.get(PATH + "/openmaic/assertion", headers={
            "X-Gateway-Internal-Secret": self.config.internal_secret
        })
        self.assertEqual(authorized.status_code, 204)
        self.assertEqual(authorized.text, "")
        token = authorized.headers["authorization"].removeprefix("Bearer ")
        jwks = self.classroom.get(PATH + "/jwks")
        self.assertEqual(jwks.status_code, 200)
        jwk = jwks.json()["keys"][0]
        self.assertNotIn("d", jwk)  # no private key exposure
        claims = jwt.decode(
            token, jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk)),
            algorithms=["RS256"], issuer=self.config.issuer, audience="openmaic",
        )
        self.assertEqual(claims["sub"], self.config.local_subject)
        self.assertLessEqual(claims["exp"] - claims["iat"], 60)
        with self.assertRaises(jwt.InvalidAudienceError):
            jwt.decode(token, jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk)),
                       algorithms=["RS256"], issuer=self.config.issuer, audience="deeptutor")
        self.assertEqual(self.classroom.get(PATH + "/session").json()["authenticated"], True)

    def test_openmaic_signing_not_configured_fails_closed(self):
        other = create_app(replace(self.config, signing_key_file=None))
        with TestClient(other, base_url=CLASSROOM) as guest:
            self.assertEqual(guest.get(PATH + "/jwks").status_code, 503)
            self.assertEqual(guest.get(PATH + "/openmaic/assertion", headers={
                "X-Gateway-Internal-Secret": self.config.internal_secret,
            }).status_code, 401)

    def test_native_deeptutor_session_requires_verified_login_and_admin_role(self):
        async def native_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/auth/login":
                assert request.method == "POST"
                assert json.loads(request.content)["password"] == PASSWORD
                return httpx.Response(200, json={"ok": True}, headers={
                    "Set-Cookie": "dt_token=native.test.jwt; HttpOnly; Path=/; SameSite=Lax",
                })
            assert request.url.path == "/api/auth/status"
            assert request.headers["authorization"] == "Bearer native.test.jwt"
            return httpx.Response(200, json={
                "enabled": True, "authenticated": True,
                "username": "local-test-admin", "is_admin": True,
            })

        original = httpx.AsyncClient
        def client_factory(*args, **kwargs):
            return original(*args, transport=httpx.MockTransport(native_handler), **kwargs)
        with patch("identity.httpx.AsyncClient", side_effect=client_factory):
            result = asyncio.run(deeptutor_native_login(
                "http://127.0.0.1:8001", "local-test-admin", PASSWORD
            ))
        self.assertEqual(result, "native.test.jwt")

    def test_native_deeptutor_refuses_disabled_or_mismatched_auth(self):
        scenarios = [
            ("no-cookie", {"enabled": True, "authenticated": True, "username": "local-test-admin", "is_admin": True}),
            ("auth-disabled", {"enabled": False, "authenticated": True, "username": "local-test-admin", "is_admin": True}),
            ("not-admin", {"enabled": True, "authenticated": True, "username": "local-test-admin", "is_admin": False}),
            ("wrong-owner", {"enabled": True, "authenticated": True, "username": "other", "is_admin": True}),
        ]
        original = httpx.AsyncClient
        for case, data in scenarios:
            async def handler(request):
                if request.url.path == "/api/auth/login":
                    headers = {} if case == "no-cookie" else {
                        "Set-Cookie": "dt_token=synthetic.native.token; HttpOnly; Path=/"
                    }
                    return httpx.Response(200, headers=headers, json={"ok": True})
                return httpx.Response(200, json=data)
            with self.subTest(case=case), patch(
                "identity.httpx.AsyncClient",
                side_effect=lambda *args, **kwargs: original(
                    *args, transport=httpx.MockTransport(handler), **kwargs
                ),
            ), self.assertRaises(PermissionError):
                asyncio.run(deeptutor_native_login(
                    "http://127.0.0.1:8001", "local-test-admin", PASSWORD
                ))

    def test_strict_native_adapter_failure_does_not_create_gateway_session(self):
        strict = create_app(replace(
            self.config, deeptutor_sync_login=True,
            deeptutor_api_origin="http://127.0.0.1:8001",
        ))
        with TestClient(strict, base_url=AUTHORITY) as client:
            csrf = client.get(PATH + "/csrf").json()["csrfToken"]
            with patch("app.deeptutor_native_login", new=AsyncMock(
                side_effect=PermissionError("native refused")
            )):
                response = client.post(
                    PATH + "/login",
                    json={"username": "local-test-admin", "password": PASSWORD},
                    headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf},
                )
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("native refused", response.text)
            self.assertFalse(client.get(PATH + "/session").json()["authenticated"])

    def test_strict_native_token_encrypted_and_used_only_on_tutor_origin(self):
        strict = create_app(replace(
            self.config, deeptutor_sync_login=True,
            deeptutor_api_origin="http://127.0.0.1:8001",
        ))
        with TestClient(strict, base_url=AUTHORITY) as shell, TestClient(
            strict, base_url=TUTOR
        ) as tutor:
            csrf = shell.get(PATH + "/csrf").json()["csrfToken"]
            with patch("app.deeptutor_native_login", new=AsyncMock(
                return_value="synthetic-native-token-not-a-real-deeptutor-jwt"
            )):
                login = shell.post(
                    PATH + "/login",
                    json={"username": "local-test-admin", "password": PASSWORD},
                    headers={"Origin": AUTHORITY, "X-CSRF-Token": csrf},
                )
            self.assertEqual(login.status_code, 200)
            self.assertTrue(login.json()["nativeDeeptutorCredentialProvisioned"])
            self.assertNotIn("synthetic-native-token", login.text)
            self.assertNotIn("dt_token", login.headers["set-cookie"])
            # Only an already-verified native adapter return is stored.
            sessions: GatewaySessions = strict.state.gateway_sessions
            with sessions._db() as db:
                row = db.execute("SELECT native_ciphertext FROM sessions").fetchone()
            self.assertTrue(row[0])
            self.assertNotIn("synthetic-native-token", row[0])

            start = tutor.get(PATH + "/sso/start?target=tutor&dest=settings", follow_redirects=False)
            auth = shell.get(start.headers["location"], follow_redirects=False)
            callback = self.sso_finish(tutor, auth.headers["location"])
            self.assertEqual(callback.status_code, 200)
            self.assertEqual(callback.json()["navigateTo"], "/settings")
            self.assertIn("dt_token=synthetic-native-token-not-a-real-deeptutor-jwt",
                          callback.headers["set-cookie"])
            self.assertTrue(tutor.get(PATH + "/session").json()["authenticated"])


if __name__ == "__main__":
    unittest.main()

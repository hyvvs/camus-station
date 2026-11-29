"""Real Caddy/FastAPI host-bound SSO smoke; random synthetic credentials only.

Uses isolated Compose with loopback 18081, tmpfs identity state and no upstream
or existing user volumes. Does not prove DeepTutor native authentication,
browser JS execution, or OpenMAIC host verifier integration.
"""

import base64
import hashlib
from http import cookies
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ["docker", "compose", "-f", "deploy/compose.identity-smoke.yaml"]
PORT = 18081
USERNAME = "synthetic-local-test"
PASSWORD = "synthetic-local-password-for-one-test-only"


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def synthetic_env():
    result = dict(os.environ)
    salt = secrets.token_bytes(16)
    verifier = hashlib.scrypt(PASSWORD.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    result["GATEWAY_LOCAL_PASSWORD_SCRYPT"] = "scrypt$16384$8$1$" + b64(salt) + "$" + b64(verifier)
    result["GATEWAY_SESSION_SECRET"] = b64(secrets.token_bytes(48))
    result["GATEWAY_INTERNAL_SECRET"] = secrets.token_urlsafe(48)
    return result


class HttpBrowser:
    def __init__(self):
        self.jars = {}

    def send(self, host, path, *, method="GET", body=None, headers=None):
        hostname = host + ".localhost:" + str(PORT)
        jar = self.jars.setdefault(host, {})
        outgoing = {"Host": hostname, **(headers or {})}
        if jar:
            outgoing["Cookie"] = "; ".join(f"{key}={value}" for key, value in jar.items())
        payload = None
        if body is not None:
            payload = json.dumps(body).encode()
            outgoing.setdefault("Content-Type", "application/json")
            outgoing.setdefault("Origin", "http://" + hostname)
        conn = HTTPConnection("127.0.0.1", PORT, timeout=7)
        try:
            conn.request(method, path, body=payload, headers=outgoing)
            response = conn.getresponse()
            status = response.status
            found_headers = response.getheaders()
            for name, value in found_headers:
                if name.lower() != "set-cookie":
                    continue
                parsed = cookies.SimpleCookie()
                parsed.load(value)
                for cookie_name, morsel in parsed.items():
                    if morsel["max-age"] == "0" or not morsel.value:
                        jar.pop(cookie_name, None)
                    else:
                        jar[cookie_name] = morsel.value
            return status, {key.lower(): value for key, value in found_headers}, response.read()
        finally:
            conn.close()


def result(response):
    return json.loads(response[2])


def expect(expected, response, label):
    assert response[0] == expected, (label, expected, response[0], response[2][:120])
    return response


def checks(client):
    health = expect(200, client.send("shell", "/gateway/health"), "gateway startup")
    assert result(health).get("upstreamSSOVerified") is False
    for host in ("shell", "tutor", "classroom"):
        expect(404, client.send(host, "/gateway/auth/verify"), "private verify")
        expect(404, client.send(host, "/gateway/auth/openmaic/assertion"), "private assertion")
    expect(404, client.send("untrusted", "/gateway/health"), "unknown Host")
    print("PASS real gateway: health, host allowlist and private endpoints blocked")

    expect(401, client.send("tutor", "/", headers={
        "X-Gateway-Internal-Secret": "forged-by-client",
        "Authorization": "Bearer fake",
    }), "tutor without session")
    expect(503, client.send("classroom", "/"), "OpenMAIC native verifier absent")
    expect(503, client.send("tutor", "/gateway/auth/sso/start?target=tutor"),
           "native DeepTutor SSO not faked")
    print("PASS real Caddy: no auth bypass, unprovisioned native SSO fail-closed")

    csrf = result(expect(200, client.send("shell", "/gateway/auth/csrf"), "csrf"))
    login = expect(200, client.send("shell", "/gateway/auth/login", method="POST",
        body={"username": USERNAME, "password": PASSWORD},
        headers={"X-CSRF-Token": csrf["csrfToken"]}), "local login")
    assert result(login)["authenticated"] is True
    assert result(client.send("shell", "/gateway/auth/session"))["authenticated"] is True
    assert result(client.send("classroom", "/gateway/auth/session"))["authenticated"] is False
    print("PASS real gateway: CSRF/login and host-only session isolation")

    start = expect(303, client.send("classroom",
        "/gateway/auth/sso/start?target=classroom"), "SSO start")
    authorize_url = urlsplit(start[1]["location"])
    assert authorize_url.netloc == "shell.localhost:" + str(PORT)
    approved = expect(303, client.send("shell", authorize_url.path + "?" +
        authorize_url.query), "SSO authorization")
    callback_url = urlsplit(approved[1]["location"])
    assert callback_url.netloc == "classroom.localhost:" + str(PORT)
    parts = parse_qs(callback_url.fragment)
    payload = {"code": parts["code"][0], "state": parts["state"][0]}
    page = expect(200, client.send("classroom", callback_url.path), "callback page")
    assert b"location.hash" in page[2] and b"script nonce=" in page[2]
    consumed = expect(200, client.send("classroom", "/gateway/auth/sso/consume",
        method="POST", body=payload), "SSO consume")
    assert result(consumed)["authenticated"] is True
    expect(403, client.send("classroom", "/gateway/auth/sso/consume",
        method="POST", body=payload), "replay rejected")
    assert result(client.send("classroom", "/gateway/auth/session"))["authenticated"] is True
    assert result(client.send("tutor", "/gateway/auth/session"))["authenticated"] is False
    expect(503, client.send("classroom", "/"), "native bridge still disabled")
    print("PASS real gateway: cross-host SSO code/nonce/callback, replay denial")

    expect(200, client.send("shell", "/gateway/auth/logout", method="POST",
        body={}, headers={"X-CSRF-Token": result(login)["csrfToken"]}), "logout")
    assert result(client.send("classroom", "/gateway/auth/session"))["authenticated"] is False
    expect(401, client.send("tutor", "/"), "logout revocation")
    print("PASS real gateway: cross-host revocation")


if __name__ == "__main__":
    env = synthetic_env()
    try:
        subprocess.run(COMPOSE + ["up", "-d"], cwd=ROOT, env=env, check=True)
        client = HttpBrowser()
        for _ in range(45):
            try:
                if client.send("shell", "/gateway/health")[0] == 200:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(0.3)
        else:
            raise AssertionError("gateway did not start within test readiness window")
        checks(client)
    finally:
        # This project has no persistent volumes; never use down -v.
        subprocess.run(COMPOSE + ["down"], cwd=ROOT, env=env, check=False)

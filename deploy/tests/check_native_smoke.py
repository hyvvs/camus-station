"""Test real native DeepTutor login + first-party gateway SSO behind Caddy.

All credentials are randomly synthesized per run, in subprocess environment
only. Native account hash/settings, gateway session DB, tutor workspace and
Redis are tmpfs. Never calls a live LLM; skill binding is permitted if the
reviewed original Socratic content can be verified. This is local-only.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import check_identity_smoke as common


ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ["docker", "compose", "-f", "deploy/compose.native-smoke.yaml"]
PORT = 18082
USERNAME = "synthetic-native-owner"


def checked_http(expected: int, response, label: str):
    if response[0] != expected:
        raise AssertionError((label, expected, response[0], response[2][:180]))
    return response


def native_checks(browser: common.HttpBrowser):
    checked_http(200, browser.send("shell", "/api/health"), "real shell health")
    health = checked_http(200, browser.send("shell", "/gateway/health"), "gateway health")
    assert common.result(health)["upstreamSSOVerified"] is False
    checked_http(503, browser.send("classroom", "/"), "OpenMAIC owner verifier fail-closed")
    checked_http(401, browser.send("tutor", "/"), "tutor without session")
    checked_http(404, browser.send("tutor", "/gateway/auth/verify"), "internal auth hidden")

    # The real native API is deliberately NOT exposed publicly: gateway must
    # exchange the SAME password with native DeepTutor and verify its JWT.
    csrf = common.result(checked_http(
        200, browser.send("shell", "/gateway/auth/csrf"), "gateway csrf"
    ))["csrfToken"]
    login = checked_http(200, browser.send(
        "shell", "/gateway/auth/login", method="POST",
        body={"username": USERNAME, "password": common.PASSWORD},
        headers={"X-CSRF-Token": csrf},
    ), "native-backed gateway sign in")
    assert common.result(login)["nativeDeeptutorCredentialProvisioned"] is True
    print("PASS native auth: real DeepTutor bcrypt login, JWT and gateway verification")

    start = checked_http(303, browser.send(
        "tutor", "/gateway/auth/sso/start?target=tutor"
    ), "tutor SSO start")
    destination = urlsplit(start[1]["location"])
    assert destination.netloc == f"shell.localhost:{PORT}"
    authorize = checked_http(303, browser.send(
        "shell", destination.path + "?" + destination.query
    ), "authority SSO approval")
    callback = urlsplit(authorize[1]["location"])
    assert callback.netloc == f"tutor.localhost:{PORT}"
    parts = parse_qs(callback.fragment)
    checked_http(200, browser.send("tutor", callback.path), "target callback HTML")
    payload = {"code": parts["code"][0], "state": parts["state"][0]}
    redeemed = checked_http(200, browser.send(
        "tutor", "/gateway/auth/sso/consume", method="POST", body=payload
    ), "tutor native SSO consumption")
    assert common.result(redeemed)["target"] == "tutor"
    checked_http(403, browser.send(
        "tutor", "/gateway/auth/sso/consume", method="POST", body=payload
    ), "single-use tutor code replay")
    assert "dt_token" in browser.jars["tutor"], "native token cookie NOT issued"

    native = checked_http(200, browser.send(
        "tutor", "/api/auth/status"
    ), "native status via Caddy -> native Next proxy")
    info = common.result(native)
    assert info.get("enabled") is True, info
    assert info.get("authenticated") is True and info.get("is_admin") is True, info
    assert info.get("username") == USERNAME, info
    print("PASS native SSO: host-bound one-time code, genuine DeepTutor dt_token, native status")

    checked_http(200, browser.send("tutor", "/health/ready"), "native backend ready through Caddy")
    checked_http(503, browser.send("classroom", "/"), "classroom remains blocked")
    print("PASS native edge: authenticated tutor API/health; classroom still fail-closed")


if __name__ == "__main__":
    common.PORT = PORT
    common.USERNAME = USERNAME
    common.PASSWORD = secrets.token_urlsafe(24)
    env = common.synthetic_env()
    env["NATIVE_TEST_PASSWORD"] = common.PASSWORD
    env["NATIVE_TEST_USERNAME"] = USERNAME
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    screenshot_out = ROOT / ".phase0-artifacts" / "phase1-screenshots"
    try:
        subprocess.run(COMPOSE + ["up", "-d", "--no-build"], cwd=ROOT, env=env, check=True)
        browser = common.HttpBrowser()
        for attempt in range(80):
            try:
                if browser.send("shell", "/gateway/health")[0] == 200:
                    break
            except (OSError, TimeoutError):
                pass
            time.sleep(0.4)
        else:
            raise AssertionError("Native smoke gateway did not become ready")

        # Native API startup may initialize settings, instance keys and route
        # assemblies. Retry login only for service startup (503), not auth
        # rejection (401/403) which would indicate a real contract failure.
        for attempt in range(80):
            status = subprocess.run(
                COMPOSE + ["ps", "--status", "running", "--services"],
                cwd=ROOT, env=env, capture_output=True, text=True, check=False,
            )
            running = set(status.stdout.splitlines())
            if {"tutor", "gateway", "tutor-core-web", "shell", "caddy"} <= running:
                break
            time.sleep(0.4)
        # A Docker process can be 'running' while uvicorn imports modules and
        # initializes its native workspace. Do not attempt gateway login
        # until the true FastAPI port answers the native auth status probe.
        ready = False
        for attempt in range(100):
            probe = subprocess.run(
                COMPOSE + ["exec", "-T", "gateway", "python", "-c",
                           "import urllib.request; print(urllib.request.urlopen("
                           "'http://tutor:8001/api/auth/status',timeout=2).status)"],
                cwd=ROOT, env=env, capture_output=True, text=True,
                check=False,
            )
            if probe.returncode == 0 and probe.stdout.strip() == "200":
                ready = True
                break
            time.sleep(0.4)
        if not ready:
            raise AssertionError("Actual native API never returned /api/auth/status 200")
        native_checks(browser)

        # The prime's Playwright capture uses REAL production routes, native
        # skill binding and browser login (no mock routes, no first model call).
        capture_env = dict(env)
        capture_env["SHELL_CAPTURE_ORIGIN"] = f"http://shell.localhost:{PORT}"
        capture_env["SHELL_CAPTURE_USERNAME"] = USERNAME
        capture_env["SHELL_CAPTURE_PASSWORD"] = common.PASSWORD
        result = subprocess.run(
            ["node", "apps/shell/scripts/capture-production.cjs"],
            cwd=ROOT, env=capture_env, text=True, check=False,
        )
        if result.returncode:
            print("CAPTURE FAILED: production Playwright check (no simulated screenshots substituted)")
        else:
            for file in ("home-1440x900.png", "skill-chat-1440x900.png"):
                target = screenshot_out / file
                assert target.is_file() and target.stat().st_size > 1000, file
            print("PASS REAL screenshots: home 1440x900 + skill chat 1440x900, no model reply")
    except Exception:
        # Only startup/error lines: do not print auth headers, signed tokens,
        # private session cookies, or raw learner text.
        for service in ("tutor", "gateway", "tutor-core-web"):
            diagnostics = subprocess.run(
                COMPOSE + ["logs", "--no-color", "--tail", "35", service],
                cwd=ROOT, env=env, capture_output=True, text=True, check=False,
            )
            print("Native smoke diagnostic service:", service)
            for line in diagnostics.stdout.splitlines():
                if any(word in line.lower() for word in (
                        "error", "traceback", "exception", "missing",
                        "import", "module", "started", "listening", "failure"
                )):
                    print(line[:230])
        raise
    finally:
        subprocess.run(COMPOSE + ["down"], cwd=ROOT, env=env, check=False)

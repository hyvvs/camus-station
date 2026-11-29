"""Test the actual fresh-owner persistent deployment, with synthetic auth only.

Never uses the operator's config or pre-existing project volumes. No model
inference, provider credentials, browser mock, or migration. Dedicated port
18106 and random project; delete only the volumes this test creates.
"""
from __future__ import annotations

import json
from pathlib import Path
import secrets
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import provision_local_owner as provision
import check_openmaic_owner_sso as http

PORT = 18106


def response(browser, host, path, expected=200, **kwargs):
    status, headers, body = browser.request(host, path, **kwargs)
    if status != expected:
        raise RuntimeError(f"Unexpected HTTP {status} (expected {expected}) at {host} {path.split('?')[0]}")
    return headers, body


def obj(browser, host, path, **kwargs):
    return json.loads(response(browser, host, path, **kwargs)[1])


def wait_ready(compose, browser):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if obj(browser, "shell", "/gateway/health")["status"] == "ok":
                provision.run([*compose, "exec", "-T", "gateway", "python", "-c",
                    "import urllib.request as u; assert u.urlopen('http://tutor:8001/api/auth/status',timeout=3).status==200; assert u.urlopen('http://classroom:3000/api/health',timeout=3).status==200"], timeout=15)
                return
        except (OSError, RuntimeError, ValueError, KeyError):
            time.sleep(1)
    raise RuntimeError("Combined stack did not become ready.")


def sso(browser, target):
    headers, _ = response(browser, target, "/gateway/auth/sso/start?target=" + target, 303)
    auth = urlsplit(headers["location"])
    assert auth.netloc == f"shell.localhost:{PORT}"
    headers, _ = response(browser, "shell", auth.path + "?" + auth.query, 303)
    callback = urlsplit(headers["location"])
    assert callback.netloc == f"{target}.localhost:{PORT}"
    response(browser, target, callback.path)
    parts = parse_qs(callback.fragment)
    body = {k: v[0] for k, v in parts.items()}
    obj(browser, target, "/gateway/auth/sso/consume", method="POST", body=body)


def main():
    http.PORT = PORT
    root = provision.ROOT / ".phase0-artifacts"
    root.mkdir(exist_ok=True)
    project = "merge-kit-provision-smoke-" + secrets.token_hex(5)
    with tempfile.TemporaryDirectory(prefix="owner-provision-", dir=root) as directory:
        env_file = Path(directory) / "synthetic.env"
        provision.ensure_fresh(project, env_file, PORT)
        original_ids = set(provision.run(["docker", "ps", "-aq"]).splitlines())
        original_volumes = set(provision.run(["docker", "volume", "ls", "-q"]).splitlines())
        username, password = "synthetic-provision-owner", secrets.token_urlsafe(30)
        auth = provision.prepare_config(env_file, username, password, PORT)
        compose = provision.compose_args(project, env_file)
        try:
            provision.bootstrap(project, env_file, auth)
            browser = http.HttpBrowser()
            wait_ready(compose, browser)
            response(browser, "tutor", "/api/auth/status", 401)
            response(browser, "classroom", "/api/stages", 401)
            csrf = obj(browser, "shell", "/gateway/auth/csrf")["csrfToken"]
            login = obj(browser, "shell", "/gateway/auth/login", method="POST",
                        body={"username": username, "password": password}, headers={"X-CSRF-Token": csrf})
            assert login["nativeDeeptutorCredentialProvisioned"] is True
            csrf = login["csrfToken"]
            sso(browser, "tutor")
            sso(browser, "classroom")
            assert obj(browser, "tutor", "/api/auth/status")["authenticated"] is True
            assert obj(browser, "classroom", "/api/stages")["stages"] == []
            catalog = obj(browser, "tutor", "/api/settings/catalog")["catalog"]["services"]["llm"]
            assert not catalog.get("active_model_id") and not catalog.get("profiles")
            print("PASS actual persistent owner provisioning, signed native sessions and empty LLM catalog", flush=True)
            chat = obj(browser, "shell", "/gateway/skill-chats/socratic", method="POST", body={}, headers={"X-CSRF-Token": csrf})
            path = "/gateway/skill-chats/" + chat["chatId"]
            _, stream = response(browser, "shell", path + "/messages", method="POST", body={"text": "/socratic-tutor fractions"}, headers={"X-CSRF-Token": csrf})
            events = [json.loads(line) for line in stream.splitlines()]
            assert [event["type"] for event in events] in (["error"], ["session", "error"])
            assert events[-1].get("code") in ("model_unavailable", "model_not_configured")
            before = obj(browser, "shell", path)
            assert before["bindings"] == chat["bindings"]
            assert not any(r["role"] == "assistant" and r["content"] for r in before["messages"])
            print("PASS real Caddy / native model-missing stream and saved skill binding", flush=True)
            provision.run([*compose, "stop"], timeout=180)
            provision.run([*compose, "up", "-d", "--no-build"], timeout=300)
            wait_ready(compose, browser)
            assert obj(browser, "tutor", "/api/auth/status")["authenticated"] is True
            assert obj(browser, "classroom", "/api/stages")["stages"] == []
            assert obj(browser, "shell", path) == before
            print("PASS full Compose stop/start preserves both native sessions and rejected-turn chat binding", flush=True)
        finally:
            provision.run([*compose, "down", "--volumes", "--remove-orphans"], timeout=180)
            assert original_ids <= set(provision.run(["docker", "ps", "-aq"]).splitlines())
            assert original_volumes <= set(provision.run(["docker", "volume", "ls", "-q"]).splitlines())
            print("PASS removed only disposable provisioning test project; preexisting containers/volumes preserved", flush=True)
    print("NOT RUN: real model inference, model transcript restart, multi-user parity.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: isolated owner provisioning (" + type(exc).__name__ + ")", file=sys.stderr)
        raise SystemExit(1)

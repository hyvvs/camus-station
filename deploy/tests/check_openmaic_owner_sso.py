"""Actual isolated OpenMAIC production owner JWT, Caddy and gateway SSO smoke.

Run (Windows / PowerShell, from the project root):
  .venv-deeptutor/Scripts/python.exe deploy/tests/check_openmaic_owner_sso.py

Builds patched pinned OpenMAIC production image (approved dev/test-only Sharp and
mathml2omml), and a real FastAPI gateway image. Starts a unique Docker Compose
project with fresh PostgreSQL on tmpfs and a private gateway state volume;
only Caddy exposes 127.0.0.1:18104. Uses random test-only credentials/RSA key
from ignored temporary files. No existing Compose project, user data volumes,
LLM/provider credentials, account migration, generation or public release.

Direct OpenMAIC GET /api/stages checks unsigned/invalid/valid owner JWT using
the real host OwnerAuthMethod registered at Next.js production startup. The
Caddy test exercises actual HTTP host-bound gateway login, one-time SSO and
forward-auth, but emulates the callback's simple browser fragment POST rather
than claiming a real browser/Playwright UI run.
"""

from __future__ import annotations

import base64
from http import cookies
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / ".phase0-artifacts"
COMPOSE_FILE = ROOT / "deploy" / "compose.openmaic-owner-smoke.yaml"
PORT = 18104
GATEWAY_ISSUER = f"http://shell.localhost:{PORT}/gateway/auth"
OWNER_SUBJECT = "owner-smoke-synthetic-01"

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "services" / "gateway"))
from identity import (  # noqa: E402
    GatewayConfig, GatewayPrincipal, OpenMaicAssertions, hash_password,
)


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def tcp_free_or_fail() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise RuntimeError("Dedicated loopback port 18104 is already occupied")


def synthetic_environment(folder: Path) -> tuple[dict[str, str], str, str]:
    username = "owner_smoke_" + secrets.token_hex(6)
    password = secrets.token_urlsafe(32)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_file = folder / "test-only-signing-key.pem"
    key_file.write_bytes(private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ))
    if os.name != "nt":
        os.chmod(key_file, 0o600)
    # Do not pass ambient model/provider keys or real user .env files to
    # Compose. Keep Docker/PowerShell-specific variables only.
    allowed = (
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "HOME", "USERPROFILE",
        "HOMEDRIVE", "HOMEPATH", "TEMP", "TMP", "COMSPEC",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "DOCKER_HOST",
        "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_BUILDKIT",
        "BUILDKIT_PROGRESS", "PROGRAMFILES", "PROGRAMFILES(X86)",
        "PROGRAMW6432", "ALLUSERSPROFILE", "DOCKER_CLI_PLUGIN_EXTRA_DIRS",
    )
    env = {name: os.environ[name] for name in allowed if name in os.environ}
    env.update({
        "OWNER_SMOKE_USERNAME": username,
        "OWNER_SMOKE_VERIFIER": hash_password(password),
        "OWNER_SMOKE_PG_PASSWORD": secrets.token_hex(22),
        "OWNER_SMOKE_SESSION_SECRET": b64(secrets.token_bytes(48)),
        "OWNER_SMOKE_INTERNAL_SECRET": secrets.token_urlsafe(48),
        "OWNER_SMOKE_RSA_FILE": str(key_file),
        "NEXT_TELEMETRY_DISABLED": "1",
    })
    return env, username, password


def _sanitized(message: str, env: dict[str, str]) -> str:
    result = message
    for key in (
        "OWNER_SMOKE_PG_PASSWORD", "OWNER_SMOKE_SESSION_SECRET",
        "OWNER_SMOKE_INTERNAL_SECRET", "OWNER_SMOKE_VERIFIER",
        "OWNER_SMOKE_RSA_FILE",
    ):
        result = result.replace(env[key], "<redacted-test-secret>")
    return result[-4500:]


def compose(project: str, env: dict[str, str], *args: str, timeout: int = 120,
            accept_failure: bool = False, input_text: str | None = None) -> subprocess.CompletedProcess:
    # Windows Docker Desktop installs the Compose plugin in Program Files.
    # Invoking its executable directly avoids plugin discovery differences
    # when the test strips ambient provider/credential environment variables.
    program_files = os.environ.get("ProgramFiles", "C:\\Program Files")
    desktop_compose = (
        Path(program_files) / "Docker" / "Docker" / "resources"
        / "cli-plugins" / "docker-compose.exe"
    )
    cli = [str(desktop_compose)] if os.name == "nt" and desktop_compose.is_file() else ["docker", "compose"]
    command = [*cli, "-f", str(COMPOSE_FILE), "-p", project, *args]
    try:
        run = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True,
            input=input_text, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Isolated Compose step timed out: " + " ".join(args)) from None
    if run.returncode != 0 and not accept_failure:
        raise RuntimeError(
            f"Isolated Compose step failed (exit {run.returncode}): {' '.join(args)}\n"
            + _sanitized(run.stdout + "\n" + run.stderr, env)
        )
    return run


class HttpBrowser:
    """HTTP client with host-isolated cookies; never uses DNS or proxy env."""

    def __init__(self):
        self.cookies: dict[str, dict[str, str]] = {}

    def request(self, host: str, path: str, *, method: str = "GET",
                body: dict | None = None, headers: dict | None = None) -> tuple[int, dict[str, str], bytes]:
        if host not in ("shell", "classroom", "tutor"):
            raise ValueError("untrusted browser host")
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("untrusted browser path")
        jar = self.cookies.setdefault(host, {})
        outgoing = {"Host": f"{host}.localhost:{PORT}", **(headers or {})}
        if jar:
            outgoing["Cookie"] = "; ".join(f"{name}={value}" for name, value in jar.items())
        payload = None
        if method not in ("GET", "HEAD", "OPTIONS"):
            outgoing.setdefault("Origin", f"http://{host}.localhost:{PORT}")
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            outgoing.setdefault("Content-Type", "application/json")
        conn = HTTPConnection("127.0.0.1", PORT, timeout=8)
        try:
            conn.request(method, path, body=payload, headers=outgoing)
            response = conn.getresponse()
            status = response.status
            response_headers = response.getheaders()
            for header, raw in response_headers:
                if header.lower() != "set-cookie":
                    continue
                morsels = cookies.SimpleCookie()
                morsels.load(raw)
                for name, value in morsels.items():
                    if value["max-age"] == "0" or not value.value:
                        jar.pop(name, None)
                    else:
                        jar[name] = value.value
            return status, {name.lower(): value for name, value in response_headers}, response.read()
        finally:
            conn.close()


def expect(response: tuple[int, dict[str, str], bytes], status: int, stage: str) -> dict:
    if response[0] != status:
        snippet = response[2][:350].decode("utf-8", "replace")
        raise RuntimeError(f"{stage}: expected HTTP {status}, got {response[0]}: {snippet}")
    if response[2]:
        return json.loads(response[2])
    return {}


def poll_ready(project: str, env: dict[str, str]) -> HttpBrowser:
    browser = HttpBrowser()
    for attempt in range(180):
        try:
            gateway = browser.request("shell", "/gateway/health")
            if gateway[0] != 200:
                time.sleep(1)
                continue
            if gateway[2] and json.loads(gateway[2]).get("status") != "ok":
                time.sleep(1)
                continue
            # With no gateway cookie Caddy itself must fail closed.
            unauthorized = browser.request("classroom", "/api/stages")
            if unauthorized[0] != 401:
                raise RuntimeError(
                    f"Classroom edge did not reject unauthenticated request: HTTP {unauthorized[0]}"
                )
            return browser
        except (ConnectionError, OSError, TimeoutError):
            time.sleep(1)
    logs = compose(project, env, "logs", "--tail", "28", "gateway", "classroom", "caddy",
                   timeout=20, accept_failure=True)
    raise RuntimeError(
        "Timed out waiting for isolated gateway/Caddy startup\n"
        + _sanitized(logs.stdout + logs.stderr, env)
    )


DIRECT_NODE = r"""
const fs = require('node:fs');
const signed = fs.readFileSync(0, 'utf8').trim();
(async () => {
  const base = 'http://127.0.0.1:3000/api/stages';
  const attempts = [
    ['unsigned', undefined],
    ['malformed', 'Bearer forged.invalid.token'],
    ['forged', 'Bearer ' + signed.slice(0, -20) + '00000000000000000000'],
    ['signed', 'Bearer ' + signed],
  ];
  const statuses = {};
  for (const [name, authorization] of attempts) {
    const headers = authorization ? { authorization } : {};
    const response = await fetch(base, { headers });
    statuses[name] = response.status;
    if (name === 'signed' && response.ok) {
      const body = await response.json();
      statuses.signedStages = Array.isArray(body.stages) ? body.stages.length : -1;
    }
  }
  process.stdout.write(JSON.stringify(statuses));
})().catch(() => { process.stderr.write('native-route-probe-failed'); process.exitCode = 1; });
"""


def probe_native_owner(project: str, env: dict[str, str], key: Path, username: str,
                       password: str) -> None:
    config = GatewayConfig(
        allowed_origins=(
            f"http://shell.localhost:{PORT}", f"http://classroom.localhost:{PORT}",
            f"http://tutor.localhost:{PORT}",
        ),
        authority_origin=f"http://shell.localhost:{PORT}",
        local_username=username,
        local_subject=OWNER_SUBJECT,
        password_verifier=env["OWNER_SMOKE_VERIFIER"],
        session_secret=secrets.token_bytes(48),
        state_dir=key.parent / "inert-native-contract",
        internal_secret=env["OWNER_SMOKE_INTERNAL_SECRET"],
        issuer=GATEWAY_ISSUER,
        signing_key_file=key,
        dev_http=True,
    )
    # Isolated verifier cryptographic test ONLY; the separate Caddy flow
    # demonstrates a real gateway session and one-use SSO.
    assertion = OpenMaicAssertions(config).sign(GatewayPrincipal(
        owner_id=OWNER_SUBJECT, subject=OWNER_SUBJECT, session_hash="synthetic-contract",
        origin=f"http://classroom.localhost:{PORT}", csrf_hash="synthetic-contract",
    ))
    call = compose(project, env, "exec", "-T", "classroom", "node", "-e",
                   DIRECT_NODE, timeout=45, input_text=assertion)
    statuses = json.loads(call.stdout.strip())
    if statuses != {
        "unsigned": 401, "malformed": 401, "forged": 401,
        "signed": 200, "signedStages": 0,
    }:
        raise RuntimeError("Native owner verifier did not enforce signed JWT: " + repr(statuses))
    print("PASS: actual production OpenMAIC /api/stages: no token 401, malformed 401, forged 401, signed 200, fresh owner stages 0")


def probe_caddy_sso(browser: HttpBrowser, username: str, password: str) -> None:
    expect(browser.request("classroom", "/api/stages"), 401, "Caddy no-session denial")
    expect(
        browser.request("classroom", "/api/stages", headers={
            "Authorization": "Bearer arbitrary.browser.forgery",
        }), 401, "Caddy forged browser header denial",
    )
    csrf = expect(browser.request("shell", "/gateway/auth/csrf"), 200, "CSRF")["csrfToken"]
    login = expect(
        browser.request("shell", "/gateway/auth/login", method="POST", body={
            "username": username, "password": password,
        }, headers={"X-CSRF-Token": csrf}), 200, "Real gateway login",
    )
    if login.get("ownerId") != OWNER_SUBJECT or not login.get("authenticated"):
        raise RuntimeError("Real gateway failed to authenticate synthetic owner")
    expect(browser.request("classroom", "/api/stages"), 401, "Classroom before SSO")
    print("PASS: Caddy rejects absent/forged identity, real gateway login binds shell-only session")

    begin = browser.request("classroom", "/gateway/auth/sso/start?target=classroom&dest=home")
    if begin[0] != 303:
        raise RuntimeError(f"Classroom SSO start failed: HTTP {begin[0]}")
    shell_location = urlsplit(begin[1]["location"])
    if shell_location.netloc != f"shell.localhost:{PORT}":
        raise RuntimeError("Unexpected SSO authority redirect origin")
    authorize = browser.request("shell", shell_location.path + "?" + shell_location.query)
    if authorize[0] != 303:
        raise RuntimeError(f"Gateway SSO authorize failed: HTTP {authorize[0]}")
    target_url = urlsplit(authorize[1]["location"])
    if target_url.netloc != f"classroom.localhost:{PORT}" or target_url.query:
        raise RuntimeError("SSO callback was not a fragment-only classroom redirect")
    fragment = parse_qs(target_url.fragment)
    code = fragment.get("code", [None])[0]
    state = fragment.get("state", [None])[0]
    if not code or not state:
        raise RuntimeError("Missing one-use browser-only SSO fragment")
    callback = browser.request("classroom", target_url.path)
    if callback[0] != 200 or b"script-src 'nonce-" not in callback[1].get(
        "content-security-policy", ""
    ).encode():
        raise RuntimeError("Classroom callback did not return CSP-bound landing page")
    consumed = expect(
        browser.request("classroom", "/gateway/auth/sso/consume",
                        method="POST", body={"code": code, "state": state}),
        200, "Real one-time classroom code consume",
    )
    if consumed.get("navigateTo") != "/" or not consumed.get("authenticated"):
        raise RuntimeError("Classroom exchange returned an unapproved target")
    stages = expect(browser.request("classroom", "/api/stages"), 200,
                    "Caddy gateway assertion -> native owner library")
    if stages.get("stages") != []:
        raise RuntimeError("Fresh isolated owner has unexpected stored stages")
    forged_header_stages = expect(
        browser.request("classroom", "/api/stages", headers={
            "Authorization": "Bearer browser.forged.token",
        }), 200, "Caddy stripped browser header and injected verified assertion",
    )
    if forged_header_stages.get("stages") != []:
        raise RuntimeError("Caddy owner response differs with forged caller Authorization")
    if browser.request("classroom", "/gateway/auth/sso/consume", method="POST",
                       body={"code": code, "state": state})[0] != 403:
        raise RuntimeError("SSO code was reusable")
    print("PASS: real Caddy host-bound SSO -> gateway session/assertion -> OpenMAIC owner-scoped 200, forgery stripped, code one-use")

    expect(browser.request("shell", "/gateway/auth/logout", method="POST",
                           headers={"X-CSRF-Token": login["csrfToken"]}),
           200, "Gateway logout")
    expect(browser.request("classroom", "/api/stages"), 401,
           "Gateway logout revokes classroom Caddy access")
    print("PASS: gateway logout revokes classroom owner access through Caddy")


def main() -> int:
    tcp_free_or_fail()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    project = "merge-kit-owner-" + secrets.token_hex(4)
    with tempfile.TemporaryDirectory(prefix="owner-sso-", dir=ARTIFACTS) as folder:
        folder_path = Path(folder).resolve()
        if ARTIFACTS.resolve() not in folder_path.parents:
            raise RuntimeError("Temporary test files escaped the ignored artifact directory")
        env, username, password = synthetic_environment(folder_path)
        started = False
        try:
            compose(project, env, "config", "--quiet", timeout=20)
            print("PASS: isolated test-only Compose schema validates; no pre-existing volumes referenced", flush=True)
            print("Building patched pinned OpenMAIC PRODUCTION and private gateway images...", flush=True)
            compose(project, env, "build", "classroom", "gateway", timeout=900)
            print("PASS: patched OpenMAIC production and FastAPI gateway Docker builds", flush=True)
            started = True
            compose(project, env, "up", "-d", "--no-build", timeout=90)
            print("PASS: isolated Postgres tmpfs, gateway, OpenMAIC and Caddy started", flush=True)
            browser = poll_ready(project, env)
            probe_native_owner(project, env, folder_path / "test-only-signing-key.pem",
                               username, password)
            probe_caddy_sso(browser, username, password)
        except Exception:
            if started:
                logs = compose(project, env, "logs", "--tail", "22", "gateway", "classroom", "caddy",
                               accept_failure=True, timeout=30)
                # Only synthetic app/operator status, with secrets redacted.
                sys.stderr.write("Isolated service logs (sanitized, tail only):\n")
                sys.stderr.write(_sanitized(logs.stdout + logs.stderr, env) + "\n")
            raise
        finally:
            compose(project, env, "down", "--volumes", "--remove-orphans",
                    accept_failure=True, timeout=90)
    tcp_free_or_fail()
    print("PASS: removed test-only Compose project, fresh DB/state volumes and RSA secret; Caddy port 18104 closed", flush=True)
    print("NOT CLAIMED: real browser JavaScript/Playwright, classroom generation, multi-user migrations or public deployment", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Prevent accidental disclosure of generated DB/password/session/JWT
        # values in command output. Compose helper has already redacted errors.
        message = str(exc)
        if len(message) > 4500:
            message = message[-4500:]
        print("FAIL: isolated OpenMAIC owner SSO smoke (" + type(exc).__name__ + "): " + message,
              file=sys.stderr)
        raise SystemExit(1)

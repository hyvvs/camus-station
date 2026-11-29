"""Real Windows DeepTutor FastAPI + gateway native sign-in and skill-chat smoke.

Run from any directory with:
  .venv-deeptutor\Scripts\python.exe deploy\tests\check_native_tutor.py

All state is created in a random, disposable, ignored .phase0-artifacts home.
The real native API binds ONLY 127.0.0.1:18101. Admin credentials are random
and never printed. The owner-approved Socratic starter is retrieved from the
exact pinned GitHub source using fetch_socratic() and its checked Git blobs.
The unchanged reviewed bytes are installed into the real native skill store.
No provider credentials, model calls or host installers are used. This is a
local integration boundary test, not an end-to-end model-answer claim.
"""

from __future__ import annotations

import asyncio
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import AsyncMock, patch

import bcrypt
import httpx
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[2]
DEEPTUTOR = ROOT / "upstream" / "deeptutor"
ARTIFACTS = ROOT / ".phase0-artifacts"
PORT = 18101
ORIGIN = "http://shell.localhost:8080"
NATIVE = "http://127.0.0.1:18101"

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "services" / "gateway"))
sys.path.insert(0, str(ROOT / "packages" / "contracts" / "python"))
from app import create_app  # noqa: E402
from deeptutor_client import (  # noqa: E402
    SOCRATIC_NATIVE, SOCRATIC_BLOB, LICENSE_BLOB, fetch_socratic,
    git_blob, prompt_body,
)
from identity import GatewayConfig, hash_password  # noqa: E402


def native_python() -> Path:
    python = (ROOT / ".venv-deeptutor" /
              ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    if not python.is_file():
        raise RuntimeError("Existing DeepTutor Python virtual environment is absent")
    return python


def fresh_native_env(home: Path) -> dict[str, str]:
    """Avoid inheriting *any* ambient provider/API credentials."""
    harmless = (
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "USERPROFILE",
        "HOMEDRIVE", "HOMEPATH", "HOME", "LANG", "LC_ALL",
    )
    env = {key: os.environ[key] for key in harmless if key in os.environ}
    env.update({
        "DEEPTUTOR_HOME": str(home),
        "PYTHONPATH": str(DEEPTUTOR),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHON_DOTENV_DISABLED": "1",
        "PYTHONUNBUFFERED": "1",
        "NO_PROXY": "127.0.0.1,localhost",
        "HTTP_PROXY": "",
        "HTTPS_PROXY": "",
    })
    return env


def free_port_or_fail() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        try:
            listener.bind(("127.0.0.1", PORT))
        except OSError:
            raise RuntimeError("Dedicated port 18101 is already occupied; no process was touched") from None


def prepare_home(home: Path, username: str, password: str) -> None:
    path = home / "data" / "user" / "settings" / "auth.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    path.write_text(json.dumps({
        "version": 1,
        "enabled": True,
        "username": username,
        "password_hash": password_hash,
        "token_expire_hours": 8,
        "cookie_secure": False,
        "private_login_hosts": [],
    }), encoding="utf-8")
    if os.name != "nt":
        os.chmod(path, 0o600)


class NativeProcess:
    def __init__(self, home: Path):
        self.home = home
        self.process: subprocess.Popen | None = None
        self.log = None

    def start(self) -> None:
        free_port_or_fail()
        self.log = (self.home / "native-startup.log").open("ab")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self.process = subprocess.Popen(
            [
                str(native_python()), "-m", "uvicorn", "deeptutor.api.main:app",
                "--host", "127.0.0.1", "--port", str(PORT),
                "--no-access-log", "--log-level", "warning",
            ],
            cwd=self.home, env=fresh_native_env(self.home),
            stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        with httpx.Client(base_url=NATIVE, timeout=1.5, trust_env=False) as client:
            for _ in range(160):
                if self.process.poll() is not None:
                    raise RuntimeError("Native API process exited before becoming ready")
                try:
                    live = client.get("/health/live")
                    ready = client.get("/health/ready")
                    if live.status_code == ready.status_code == 200:
                        return
                except httpx.TransportError:
                    pass
                time.sleep(0.25)
        raise RuntimeError("Native API did not become ready on dedicated loopback port")

    def stop(self) -> None:
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=12)
            self.process = None
        if self.log is not None:
            self.log.close()
            self.log = None
        # On Windows, the venv python.exe redirector may exit a moment before
        # its base Python child releases uvicorn's listening socket. Wait for
        # the dedicated port to close; never kill an unrelated system PID.
        for _ in range(80):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.25)
                if sock.connect_ex(("127.0.0.1", PORT)) != 0:
                    return
            time.sleep(0.1)
        raise RuntimeError("Dedicated loopback port is still listening after shutdown")


def expect_http(response: httpx.Response, code: int, label: str) -> dict:
    if response.status_code != code:
        raise RuntimeError(f"{label}: expected HTTP {code}, got {response.status_code}")
    return response.json()


def new_gateway_config(home: Path, username: str, password: str) -> GatewayConfig:
    return GatewayConfig(
        allowed_origins=(ORIGIN,), authority_origin=ORIGIN,
        local_username=username, local_subject="isolated-gateway-owner",
        password_verifier=hash_password(password),
        session_secret=secrets.token_bytes(48),
        state_dir=home / "gateway-private",
        internal_secret=secrets.token_urlsafe(48),
        issuer=ORIGIN + "/gateway/auth",
        deeptutor_api_origin=NATIVE, deeptutor_sync_login=True,
        dev_http=True,
    )


def run_checks(home: Path, native: NativeProcess, username: str, password: str) -> None:
    from chat_api import WORKSPACE
    from skill_chats import SkillChats
    from skill_registry import SkillRegistry

    native.start()
    with httpx.Client(base_url=NATIVE, timeout=4, trust_env=False) as api:
        status = expect_http(api.get("/api/auth/status"), 200, "Native unauthenticated status")
        if status.get("enabled") is not True or status.get("authenticated") is not False:
            raise RuntimeError("Native API must require login, not run with auth disabled")
        expect_http(api.get("/health/live"), 200, "Native liveness")
        expect_http(api.get("/health/ready"), 200, "Native readiness")
    print("PASS: isolated DeepTutor HTTP liveness/readiness and native auth-required status")

    config = new_gateway_config(home, username, password)
    verified_skill, verified_notice = asyncio.run(fetch_socratic())
    if (
        git_blob(verified_skill) != SOCRATIC_BLOB
        or git_blob(verified_notice) != LICENSE_BLOB
    ):
        raise RuntimeError("Pinned skill source or notice differs from the reviewed Git blob")
    print("PASS: exact pinned Socratic SKILL.md and LICENSE verified against reviewed Git blobs")
    # Cache ONLY the already-reviewed original bytes for this run. The native
    # DeepTutor skill service, gateway registry and JWT verification are real;
    # neither pinned blob expectation nor any HTTP transport is mocked.
    with ExitStack() as overrides:
        overrides.enter_context(patch(
            "chat_api.fetch_socratic",
            new=AsyncMock(return_value=(verified_skill, verified_notice)),
        ))

        app = create_app(config)
        with TestClient(app, base_url=ORIGIN) as client:
            if client.get("/gateway/skill-chats").status_code != 401:
                raise RuntimeError("Unauthenticated skill-chat access was not denied")
            csrf = expect_http(
                client.get("/gateway/auth/csrf"), 200, "Gateway CSRF"
            )["csrfToken"]
            login = client.post(
                "/gateway/auth/login",
                json={"username": username, "password": password},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
            )
            signed_in = expect_http(login, 200, "Gateway strict native login")
            if signed_in.get("nativeDeeptutorCredentialProvisioned") is not True:
                raise RuntimeError("Gateway did not verify and retain the native token")
            csrf = signed_in["csrfToken"]
            if client.post("/gateway/skill-chats/socratic", json={}).status_code != 403:
                raise RuntimeError("Authenticated skill-chat mutation did not require CSRF")
            created = client.post(
                "/gateway/skill-chats/socratic", json={},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
            )
            chat = expect_http(created, 200, "Native-backed skill-chat creation")
            if (not chat.get("chatId") or len(chat.get("bindings", [])) != 1
                    or chat["bindings"][0]["skillId"] != "socratic-tutor"
                    or chat["bindings"][0]["status"] != "active"):
                raise RuntimeError("Created chat did not persist its active skill binding")
            chat_id = chat["chatId"]
            cookies = dict(client.cookies)
            origin_principal = app.state.gateway_sessions.principal(
                client.cookies.get(config.session_cookie), ORIGIN
            )
            if origin_principal is None:
                raise RuntimeError("Gateway principal disappeared after valid login")
            native_token = app.state.gateway_sessions.native_token_for_session(origin_principal)
            if not native_token:
                raise RuntimeError("No live, backend-issued native token remained")
            if client.get("/gateway/skill-chats/" + chat_id).status_code != 200:
                raise RuntimeError("Gateway cannot read its new chat")
        registry = SkillRegistry(config.state_dir / "skills")
        installed = registry.detail(config.local_subject, "socratic-tutor", workspace=WORKSPACE)
        if (
            installed.get("enabled") is not True
            or installed.get("gitCommit") is not None
            or not installed.get("versionRef", "").startswith("sha256:")
            or registry.read(config.local_subject, "socratic-tutor") != verified_skill
            or registry.read(
                config.local_subject, "socratic-tutor", "LICENSE.md",
                inherited_notice=True,
            ) != verified_notice
        ):
            raise RuntimeError("Canonical installed skill/notice differ from reviewed pinned bytes")
        print("PASS: strict gateway login, CSRF denial, real native skill creation and active chat binding")
        print("PASS: gateway canonical registry retains original pinned skill/license bytes and local SHA-256 version")

        # Probe the REAL native skill API, not a TestClient/mock transport.
        with httpx.Client(base_url=NATIVE, timeout=4, trust_env=False) as api:
            before = expect_http(
                api.get("/api/auth/status", headers={"Authorization": "Bearer " + native_token}),
                200, "Native token verification",
            )
            if (before.get("authenticated") is not True
                    or before.get("username") != username
                    or before.get("is_admin") is not True):
                raise RuntimeError("Native backend did not verify the expected admin")
            catalog = expect_http(
                api.get("/api/settings/catalog",
                        headers={"Authorization": "Bearer " + native_token}),
                200, "Native redacted model catalog",
            ).get("catalog", {})
            llm = catalog.get("services", {}).get("llm", {})
            if llm.get("active_model_id") is not None or llm.get("profiles"):
                raise RuntimeError("Disposable native home unexpectedly has an active model")
            print("PASS: native redacted model catalog confirms no configured LLM (no inference attempted)")
            skill = expect_http(
                api.get("/api/skills/" + SOCRATIC_NATIVE,
                        headers={"Authorization": "Bearer " + native_token}),
                200, "Native skill detail",
            )
            if prompt_body(str(skill.get("content") or "")) != prompt_body(
                verified_skill.decode("utf-8")
            ):
                raise RuntimeError("Native installed skill differs from the reviewed pinned source")
        print("PASS: real DeepTutor admin JWT validation and native installed reviewed skill read")

        # Exercise the actual WebSocket start_turn path without a provider.
        # The native catalog is empty and the process inherited no provider
        # credentials; a fabricated reply or a successful completion is a failure.
        with TestClient(create_app(config), base_url=ORIGIN, cookies=cookies) as no_model:
            csrf = expect_http(no_model.get("/gateway/auth/csrf"), 200, "Gateway CSRF for no-model turn")["csrfToken"]
            reply = no_model.post(
                "/gateway/skill-chats/" + chat_id + "/messages",
                json={"text": "/socratic-tutor fractions"},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
            )
            if reply.status_code != 200:
                raise RuntimeError("Native no-model stream failed before protocol response")
            events = [json.loads(line) for line in reply.text.splitlines() if line.strip()]
            if [event.get("type") for event in events] not in (["error"], ["session", "error"]):
                raise RuntimeError("Native empty model catalog did not produce a terminal rejection without content")
            if events[-1].get("code") not in ("model_unavailable", "model_not_configured"):
                raise RuntimeError("Native failure was not the expected empty-model rejection")
            if events[-1].get("message") not in (
                "No usable model is configured. Open Model settings to configure one, then try again.",
                "No model is configured. Open Model settings, then return to this conversation.",
            ):
                raise RuntimeError("Native model error was not safely redacted")
            empty = expect_http(no_model.get("/gateway/skill-chats/" + chat_id), 200, "No-model conversation")
            # The admin native runtime may admit a turn and persist a failed
            # user submission. Preserve that actual history and native ID.
            if (empty.get("bindings") != chat["bindings"] or any(
                row.get("role") == "assistant" and row.get("content")
                for row in empty.get("messages", [])
            )):
                raise RuntimeError("Rejected model turn fabricated an answer or lost its binding")
            if events[0].get("type") == "session" and empty.get("nativeSessionId") != events[0].get("sessionId"):
                raise RuntimeError("Failed native turn mapping was lost")
        print("PASS: actual native WebSocket rejects turn with empty model catalog; safe error, no fabricated transcript or lost binding")
        print("Native error classification:", events[-1].get("code", "generic"))

        native.stop()
        native.start()
        with httpx.Client(base_url=NATIVE, timeout=4, trust_env=False) as api:
            persistent = expect_http(
                api.get("/api/auth/status", headers={"Authorization": "Bearer " + native_token}),
                200, "Native JWT after restart",
            )
            if persistent.get("authenticated") is not True:
                raise RuntimeError("Native JWT did not survive restart in isolated home")
            restarted_skill = expect_http(
                api.get("/api/skills/" + SOCRATIC_NATIVE,
                        headers={"Authorization": "Bearer " + native_token}),
                200, "Native skill after restart",
            )
            if prompt_body(str(restarted_skill.get("content") or "")) != prompt_body(
                verified_skill.decode("utf-8")
            ):
                raise RuntimeError("Native reviewed skill changed across backend restart")

        with TestClient(create_app(config), base_url=ORIGIN, cookies=cookies) as reloaded:
            recovered = expect_http(
                reloaded.get("/gateway/skill-chats/" + chat_id), 200,
                "Gateway skill-chat after restart",
            )
            if (recovered.get("bindings") != chat["bindings"] or
                    recovered.get("nativeSessionId") != empty.get("nativeSessionId") or
                    recovered.get("messages") != empty.get("messages")):
                raise RuntimeError("Gateway binding/session changed across cold app restart")
            if expect_http(reloaded.get("/gateway/auth/session"), 200,
                           "Gateway session after restart").get("authenticated") is not True:
                raise RuntimeError("Gateway session not durable")
            renewed = expect_http(reloaded.get("/gateway/auth/csrf"), 200,
                                  "Gateway CSRF after restart")["csrfToken"]
            second = reloaded.post(
                "/gateway/skill-chats/socratic", json={},
                headers={"Origin": ORIGIN, "X-CSRF-Token": renewed},
            )
            expect_http(second, 200, "Second skill-chat with reused native skill")
        rows = SkillChats(config.state_dir / "skill-chats").list(
            config.local_subject, WORKSPACE
        )
        if len(rows) != 2 or chat_id not in {row["chatId"] for row in rows}:
            raise RuntimeError("The gateway did not persist both real-backed chats")
        print("PASS: native backend and gateway restart retained JWT, skill and chat bindings")
    print("NOT RUN: model/LLM inference, SSE answer quality or provider calls")


def main() -> int:
    if not ARTIFACTS.is_dir():
        ARTIFACTS.mkdir(parents=True)
    native_python()
    free_port_or_fail()
    username = "synthetic_" + secrets.token_hex(6)
    password = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(prefix="native-tutor-", dir=ARTIFACTS) as folder:
        home = Path(folder).resolve()
        if ARTIFACTS.resolve() not in home.parents:
            raise RuntimeError("Test home unexpectedly escaped ignored artifact directory")
        prepare_home(home, username, password)
        native = NativeProcess(home)
        try:
            run_checks(home, native, username, password)
        finally:
            native.stop()
    free_port_or_fail()
    print("PASS: native process stopped, dedicated port closed, disposable test home removed")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        # Never include generated credentials, raw JWTs or native log contents.
        print("FAIL: isolated native tutor smoke (" + type(exc).__name__ + ")", file=sys.stderr)
        sys.exit(1)

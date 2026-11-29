"""Opt-in Socratic live acceptance (native Windows or local Caddy/Compose).

No environment/config-file credential discovery, provider SDK, subprocess,
automatic retry of model POST, or default live run.

Operator runbook (from repository root; Python 3.11, interactive terminal):

  python -B -m unittest discover -s deploy/tests -p test_check_live_socratic.py -v
  python -B deploy/tests/check_live_socratic.py

The second command intentionally exits 2 (live NOT RUN). Before either live
mode, complete ADR 0006's proxy/SSO checks and provision a disposable local
owner, matching gateway/native login, persistent private state and native
Settings with ONLY the operator-selected, approved API/local model. Clear
background task model overrides; disable any account/OAuth provider and do
not inherit provider credentials from the host or unrelated settings. The
harness never reads or supplies provider keys. No provider is recommended.

Set $provider and $model in PowerShell to the exact chosen provider binding
and model string from native Settings (NOT an API key or account token).
Compose: start the existing local+identity+tutor-core profiles per
deploy/README.md, with a separate development project/private volumes.

  python -B deploy/tests/check_live_socratic.py --preflight --deployment compose --port 8080 --provider "$provider" --model "$model"
  python -B deploy/tests/check_live_socratic.py --live --deployment compose --port 8080 --provider "$provider" --model "$model"

At BOTH STOPPED prompt, in another terminal stop the actual selected
project's gateway and tutor-core-api (same project/flags used at launch):

  docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile tutor-core stop gateway tutor-core-api
  docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile tutor-core ps -a gateway tutor-core-api

Confirm both are stopped, type BOTH STOPPED into harness. At BOTH RESTARTED
prompt, use the same project and flags:

  docker compose --env-file deploy/gateway.local.env -f deploy/compose.dev.yaml --profile local --profile identity --profile tutor-core start tutor-core-api gateway

Wait for readiness; do not down -v, recreate state, switch models or re-login.
If a custom project name/port was used, retain it in every command.

Native Windows: run existing native API and gateway as separate loopback
processes, with explicit private environment/state prepared by the operator,
not this script. Gateway origins shell.localhost:18080 and
tutor.localhost:18080 (http, DEV_HTTP), authority shell.localhost:18080,
GATEWAY_DEEPTUTOR_API_URL=http://127.0.0.1:18101, native sync enabled.
Example process commands after private provisioning in separate terminals:

  .venv-deeptutor\Scripts\python.exe -m uvicorn deeptutor.api.main:app --host 127.0.0.1 --port 18101 --no-access-log
  # With gateway venv active and PYTHONPATH containing services/gateway and packages/contracts/python:
  python -m uvicorn app:create_app --factory --host 127.0.0.1 --port 18080 --no-access-log

Native startup also needs the pinned upstream/deeptutor on PYTHONPATH and
an explicit disposable DEEPTUTOR_HOME, as in check_native_tutor.py.

  python -B deploy/tests/check_live_socratic.py --preflight --deployment windows --port 18080 --native-port 18101 --provider "$provider" --model "$model"
  python -B deploy/tests/check_live_socratic.py --live --deployment windows --port 18080 --native-port 18101 --provider "$provider" --model "$model"

Stop both native host processes using their own terminals, preserving their
state, then restart those same commands. Windows direct mode independently
checks both listeners down/up; it is NOT proof of Caddy transport. Compose
mode uses only Caddy ingress; native stop/start must be attested and verified
with Compose ps by operator (Caddy auth depends on gateway).

Preflight logs in and performs read-only native settings checks, no model
calls. Live requires explicit RUN LIVE and FOLLOW UP confirmations; the
application may make multiple underlying model calls (tools, session title,
provider retries). No harness retries of message POST. On failure inspect
the existing chat in the operator's app; do not blindly retry. Model outputs,
cookies, passwords, settings payloads and trace content are never printed or
written by this script. It creates a fresh persistent synthetic chat; leave
state intact until evidence is reviewed. Pedagogical quality, full browser
acceptance and actual service process restart evidence require operator review.
"""
from __future__ import annotations

import argparse
import getpass
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import json
import re
import socket
import sys
import time
from urllib.parse import parse_qs, urlsplit

NATIVE_SKILL = "merge-socratic-tutor-469868f4489c"
PREFIX = f"Use the installed {NATIVE_SKILL} skill for this turn. Read its guidance with read_skill before answering.\n\n"
FIRST = "Teach me fractions. I am a beginner. Ask me one diagnostic question at a time."
FOLLOWUP = "I think one half is larger than one third because two is smaller than three."
MAX_BODY = 16 * 1024 * 1024
MAX_LINE = 1024 * 1024
MAX_EVENTS = 20000
MIN_STREAM_GAP = 0.05


class CheckFailed(RuntimeError):
    """Only fixed, safe diagnostics; never include response or credential text."""


def require(condition, label):
    if not condition:
        raise CheckFailed(label)


def object_json(raw):
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        raise CheckFailed("Invalid JSON response.") from None
    require(isinstance(value, dict), "Expected a JSON object.")
    return value


def identifier(value):
    require(isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,160}", value)),
            "Invalid conversation identifier.")
    return value


class Edge:
    """Only literal loopback TCP, fixed virtual hosts, no redirects/proxies."""
    def __init__(self, port, native_port=None):
        require(type(port) is int and 1 <= port <= 65535, "Invalid local port.")
        require(native_port is None or (type(native_port) is int and 1 <= native_port <= 65535
                                       and native_port != port), "Invalid separate native port.")
        self.port = port
        self.native_port = native_port
        self.cookies = {"shell": {}, "tutor": {}}

    def origin(self, host):
        require(host in self.cookies, "Unknown local host.")
        return f"http://{host}.localhost:{self.port}"

    def open(self, host, path, method="GET", payload=None, csrf=None, timeout=15):
        origin = self.origin(host)
        require(path.startswith("/") and not path.startswith("//") and "\r" not in path and "\n" not in path,
                "Invalid local request path.")
        direct_native = (self.native_port is not None and host == "tutor"
                         and not path.startswith("/gateway/"))
        headers = {"Host": urlsplit(origin).netloc, "Accept-Encoding": "identity", "Connection": "close"}
        jar = self.cookies[host]
        # In direct Windows mode send only the genuine native credential to
        # native API; no gateway session/CSRF or internal proxy credential.
        if direct_native:
            jar = {k: v for k, v in jar.items() if k == "dt_token"}
        if jar:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in jar.items())
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if method != "GET":
            headers["Origin"] = origin
        if csrf:
            headers["X-CSRF-Token"] = csrf
        conn = HTTPConnection("127.0.0.1", self.native_port if direct_native else self.port, timeout=timeout)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            for name, value in response.getheaders():
                if name.lower() != "set-cookie":
                    continue
                jar = SimpleCookie()
                jar.load(value)
                for key, item in jar.items():
                    if direct_native and key != "dt_token":
                        continue
                    # Never persist or forward domain cookies to another host.
                    require(not item["domain"], "Unexpected domain-scoped cookie.")
                    if item["max-age"] == "0" or not item.value:
                        self.cookies[host].pop(key, None)
                    else:
                        self.cookies[host][key] = item.value
            return conn, response
        except BaseException:
            conn.close()
            raise

    def request(self, host, path, *, expected=200, method="GET", payload=None, csrf=None):
        conn, response = self.open(host, path, method, payload, csrf)
        try:
            require(response.status == expected, f"Unexpected HTTP status ({response.status}).")
            raw = response.read(MAX_BODY + 1)
            require(len(raw) <= MAX_BODY, "Response exceeded acceptance limit.")
            return raw, response.getheader("Location")
        finally:
            conn.close()

    def json(self, host, path, **kwargs):
        return object_json(self.request(host, path, **kwargs)[0])

    def available(self):
        try:
            self.request("shell", "/gateway/health")
            return True
        except (OSError, CheckFailed):
            return False

    def native_available(self):
        require(self.native_port is not None, "Independent native probe requires Windows direct mode.")
        try:
            self.request("tutor", "/health/ready")
            return True
        except (OSError, CheckFailed):
            return False

    @staticmethod
    def listener_closed(port):
        """For direct Windows mode only: readiness failure alone isn't a stop."""
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                return False
        except ConnectionRefusedError:
            return True
        except OSError:
            return False

    def stream(self, chat, text, csrf):
        conn, response = self.open("shell", "/gateway/skill-chats/" + identifier(chat) + "/messages",
                                   "POST", {"text": text}, csrf, timeout=320)
        try:
            require(response.status == 200, f"Turn HTTP status ({response.status}).")
            require((response.getheader("Content-Type") or "").split(";")[0] == "application/x-ndjson",
                    "Expected streaming NDJSON.")
            start = time.monotonic()
            for _ in range(MAX_EVENTS):
                line = response.readline(MAX_LINE + 1)
                if not line:
                    return
                require(len(line) <= MAX_LINE and line.endswith(b"\n"), "Invalid or oversized NDJSON line.")
                require(time.monotonic() - start <= 330, "Turn exceeded acceptance deadline.")
                yield object_json(line), time.monotonic()
            raise CheckFailed("Too many stream events.")
        finally:
            conn.close()


def login(edge, username, password):
    edge.request("shell", "/gateway/skill-chats", expected=401)
    if edge.native_port is None:
        edge.request("tutor", "/api/auth/status", expected=401)
    else:
        unauthenticated = edge.json("tutor", "/api/auth/status")
        require(unauthenticated.get("enabled") is True and unauthenticated.get("authenticated") is False,
                "Direct native API must require authentication.")
    csrf = edge.json("shell", "/gateway/auth/csrf")["csrfToken"]
    signed = edge.json("shell", "/gateway/auth/login", method="POST",
                       payload={"username": username, "password": password}, csrf=csrf)
    require(signed.get("authenticated") is True and signed.get("nativeDeeptutorCredentialProvisioned") is True,
            "Gateway must verify native account credentials.")
    # Same validated SSO handoff as the native smoke. Never follow arbitrary URLs.
    _, location = edge.request("tutor", "/gateway/auth/sso/start?target=tutor", expected=303)
    auth = urlsplit(location or "")
    require(auth.scheme + "://" + auth.netloc == edge.origin("shell") and not auth.fragment
            and auth.path == "/gateway/auth/sso/authorize", "Unexpected authority redirect.")
    _, location = edge.request("shell", auth.path + "?" + auth.query, expected=303)
    callback = urlsplit(location or "")
    require(callback.scheme + "://" + callback.netloc == edge.origin("tutor")
            and callback.path == "/gateway/auth/sso/callback" and not callback.query,
            "Unexpected native callback.")
    parts = parse_qs(callback.fragment, strict_parsing=True)
    require(set(parts) == {"code", "state"} and all(len(v) == 1 for v in parts.values()),
            "Invalid one-time SSO response.")
    edge.request("tutor", callback.path)
    body = {k: v[0] for k, v in parts.items()}
    edge.json("tutor", "/gateway/auth/sso/consume", method="POST", payload=body)
    edge.request("tutor", "/gateway/auth/sso/consume", method="POST", payload=body, expected=403)
    verify_login(edge, username)
    return signed["csrfToken"]


def verify_login(edge, username):
    gateway = edge.json("shell", "/gateway/auth/session")
    require(gateway.get("authenticated") is True, "Gateway session did not survive.")
    native = edge.json("tutor", "/api/auth/status")
    require(native.get("enabled") is True and native.get("authenticated") is True
            and native.get("is_admin") is True and native.get("username") == username,
            "Expected verified native development admin.")
    edge.request("tutor", "/health/ready")


def selected_model(settings, options, expected_provider, expected_model):
    """Check explicitly selected persisted model, not an ambient fallback.

    Settings is the native *redacted* endpoint. Never log or store its body.
    Require task models to inherit so title generation cannot select another
    provider. Refuse unrecognized or OAuth-based provider bindings.
    """
    catalog = settings.get("catalog", {})
    services = catalog.get("services", {})
    llm = services.get("llm", {})
    pid, mid = llm.get("active_profile_id"), llm.get("active_model_id")
    require(isinstance(pid, str) and pid and isinstance(mid, str) and mid,
            "No explicit active LLM profile and model in Settings.")
    require(options.get("active") == {"profile_id": pid, "model_id": mid},
            "Native model options do not match persisted active selection.")
    profiles = [p for p in llm.get("profiles", []) if p.get("id") == pid]
    require(len(profiles) == 1, "Active LLM profile is missing or ambiguous.")
    models = [m for m in profiles[0].get("models", []) if m.get("id") == mid]
    require(len(models) == 1 and models[0].get("model") == expected_model,
            "Persisted model does not match the operator's selected model.")
    matched = [m for m in options.get("options", []) if m.get("profile_id") == pid and m.get("model_id") == mid]
    require(len(matched) == 1 and matched[0].get("is_active_default") is True
            and matched[0].get("provider") == expected_provider
            and matched[0].get("model") == expected_model,
            "Effective native model selection does not match explicit operator choice.")
    providers = [p for p in settings.get("providers", {}).get("llm", [])
                 if p.get("value") == expected_provider]
    require(len(providers) == 1 and providers[0].get("auth_mode") == "api_key"
            and expected_provider not in {"openai_codex", "github_copilot", "codebuddy", "claude_code"},
            "OAuth/account-based or unrecognized provider is prohibited.")
    task = services.get("task", {})
    require(task.get("mode") in (None, "inherit") and not task.get("overrides")
            and not task.get("active_profile_id") and not task.get("active_model_id"),
            "Clear task-model overrides in the disposable Settings workspace first.")
    return pid, mid


def preflight(edge, provider, model):
    # No /test, OAuth, model-list fetch, or provider endpoint invocation.
    return selected_model(edge.json("tutor", "/api/settings"),
                          edge.json("tutor", "/api/settings/llm-options"), provider, model)


def consume_stream(events, expected_session=None):
    sid = None
    content = []
    times = []
    done = False
    done_at = None
    for event, at in events:
        require(not done, "Unexpected event after terminal stream event.")
        kind = event.get("type")
        if kind == "session":
            new = identifier(event.get("sessionId"))
            require((sid is None or new == sid) and (expected_session is None or new == expected_session),
                    "Native session changed during turn.")
            sid = new
        elif kind == "content":
            require(sid is not None and isinstance(event.get("content"), str),
                    "Content arrived without valid native session.")
            if event["content"].strip():
                times.append(at)
            content.append(event["content"])
        elif kind == "activity":
            pass
        elif kind == "done":
            require(event.get("status") == "completed", "Native turn did not complete.")
            done, done_at = True, at
        else:
            raise CheckFailed("Stream error or unexpected event.")
    require(sid is not None and done, "Incomplete native stream.")
    require(len(times) >= 2 and times[-1] - times[0] >= MIN_STREAM_GAP and done_at >= times[-1],
            "No temporally separated incremental content events (buffering or single-chunk reply).")
    return sid, "".join(content), {"content_events": len(times),
                                    "content_span_seconds": round(times[-1] - times[0], 3)}


def projected(messages, native=False):
    require(isinstance(messages, list), "Missing transcript.")
    rows = []
    for row in messages:
        if row.get("role") not in ("user", "assistant"):
            continue
        value = row.get("content")
        require(isinstance(value, str) and value.strip(), "Empty transcript message.")
        mid = row.get("id")
        require(type(mid) is int and mid > 0, "Invalid native message ID.")
        if native and row["role"] == "user":
            require(value.startswith(PREFIX), "Native turn lacks the Socratic skill instruction.")
            value = value.removeprefix(PREFIX)
        rows.append({"id": mid, "role": row["role"], "content": value})
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate transcript message ID.")
    return rows


def binding(row, chat, sid):
    require(row.get("chatId") == chat and row.get("nativeSessionId") == sid,
            "Gateway binding points at a different native chat.")
    bindings = row.get("bindings", [])
    require(len(bindings) == 1 and bindings[0].get("skillId") == "socratic-tutor"
            and bindings[0].get("status") == "active"
            and re.fullmatch(r"sha256:[0-9a-f]{64}", str(bindings[0].get("versionRef", ""))) is not None,
            "Expected one active version-pinned Socratic binding.")
    return bindings


def trace_skill_read(events):
    """Read exact persisted native tool evidence, not generic gateway activity."""
    calls = set()
    for event in events:
        meta = event.get("metadata") or {}
        cid = meta.get("tool_call_id")
        if (event.get("type") == "tool_call" and event.get("content") == "read_skill"
                and isinstance(cid, str) and cid and (meta.get("args") or {}).get("name") == NATIVE_SKILL):
            calls.add(cid)
        if event.get("type") == "tool_result" and meta.get("tool") == "read_skill" and cid in calls:
            tool = meta.get("tool_metadata") or {}
            if (tool.get("skill") == NATIVE_SKILL and tool.get("file") == "SKILL.md"
                    and type(tool.get("char_count")) is int and tool["char_count"] > 0
                    and meta.get("success") is not False):
                return True
    return False


def trace_model_output(events):
    """Require actual native model chunk/call-completion metadata, not activity."""
    content_calls = set()
    completed_calls = set()
    for event in events:
        meta = event.get("metadata") or {}
        cid = meta.get("call_id")
        if not isinstance(cid, str) or not cid:
            continue
        if (event.get("type") == "content" and meta.get("trace_kind") == "llm_chunk"
                and isinstance(event.get("content"), str) and event["content"].strip()):
            content_calls.add(cid)
        if (meta.get("trace_kind") == "call_status" and meta.get("call_state") == "complete"
                and type(meta.get("content_chars")) is int and meta["content_chars"] > 0):
            completed_calls.add(cid)
    return bool(content_calls & completed_calls)


def native_trace(edge, sid, mid):
    path = f"/api/sessions/{identifier(sid)}/messages/{mid}/events"
    after = 0
    result = []
    for _ in range(20):
        trace = edge.json("tutor", path + f"?after_seq={after}&limit=500")
        require(trace.get("session_id") == sid and trace.get("message_id") == mid
                and trace.get("turn_id"), "Trace does not identify native completed turn.")
        events = trace.get("events")
        require(isinstance(events, list), "Missing native trace events.")
        for e in events:
            require(type(e.get("seq")) is int and e["seq"] > after, "Native trace sequence is not increasing.")
            after = e["seq"]
            result.append(e)
        if trace.get("complete") is True:
            require(trace.get("last_seq") == after, "Incomplete native trace.")
            return result
        require(events and trace.get("next_seq") == after, "Native trace pagination stalled.")
    raise CheckFailed("Native trace exceeded acceptance limit.")


def snapshot(edge, chat, sid):
    row = edge.json("shell", "/gateway/skill-chats/" + identifier(chat))
    bound = binding(row, chat, sid)
    native = edge.json("tutor", "/api/sessions/" + identifier(sid))
    require(native.get("id") == sid and native.get("status") == "completed",
            "Native transcript session ID or completed status changed.")
    native_rows = projected(native.get("messages"), native=True)
    require(native_rows == projected(row.get("messages")), "Gateway and native transcript differ.")
    return bound, native_rows


def check_turn(edge, chat, csrf, text, previous=None, expected_session=None):
    # No retry: an ambiguous timeout may already have committed a billable turn.
    sid, streamed, stats = consume_stream(edge.stream(chat, text, csrf), expected_session)
    bound, rows = snapshot(edge, chat, sid)
    old = previous or []
    require(rows[:len(old)] == old and len(rows) == len(old) + 2,
            "Native transcript lost history or did not append exactly one user/assistant pair.")
    user, assistant = rows[-2:]
    require(user["role"] == "user" and user["content"] == text
            and assistant["role"] == "assistant", "Unexpected persisted turn roles or input.")
    require(assistant["content"].strip() in streamed.strip(), "Persisted assistant text was not streamed.")
    trace = native_trace(edge, sid, assistant["id"])
    require(trace_skill_read(trace),
            "Native trace lacks successful read_skill for the pinned starter.")
    require(trace_model_output(trace), "Native trace lacks completed model output evidence.")
    return sid, bound, rows, stats


def confirm(message, answer):
    require(input(message).strip() == answer, "Operator declined or did not explicitly confirm.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Explicitly allow two synthetic tutoring turns.")
    mode.add_argument("--preflight", action="store_true", help="Only verify native login and configured model; no model turn.")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--native-port", type=int, help="Separate native loopback API port; required only for Windows direct mode.")
    parser.add_argument("--provider", help="Exact native Settings provider binding chosen by operator.")
    parser.add_argument("--model", help="Exact configured model ID/name chosen by operator.")
    parser.add_argument("--deployment", choices=("windows", "compose"))
    args = parser.parse_args(argv)
    if not (args.live or args.preflight):
        print("NOT RUN: choose --preflight or --live, explicit model/provider and operator confirmation.")
        return 2
    if not all((args.provider, args.model, args.deployment)) or not sys.stdin.isatty():
        print("NOT RUN: explicit provider, model, deployment and interactive terminal required.")
        return 2
    if (args.deployment == "windows") != (args.native_port is not None):
        print("NOT RUN: Windows requires --native-port; Compose uses Caddy only.")
        return 2
    edge = Edge(args.port, args.native_port)
    username = input("Disposable local gateway/native admin username (not provider account): ").strip()
    password = getpass.getpass("Matching local gateway/native password: ")
    try:
        csrf = login(edge, username, password)
    finally:
        del password
    selection = preflight(edge, args.provider, args.model)
    print("PASS: verified native SSO and explicit non-OAuth Settings model; task model inherits.")
    if args.preflight:
        print("NOT RUN: live stream and restart (preflight only).")
        return 0
    confirm("Confirm isolated development state, approved configured credentials only (no ambient provider credentials), "
            "and billable synthetic turns. Type RUN LIVE: ", "RUN LIVE")
    created = edge.json("shell", "/gateway/skill-chats/socratic", method="POST", payload={}, csrf=csrf)
    chat = identifier(created.get("chatId"))
    binding(created, chat, None)
    sid, bound, rows, stats = check_turn(edge, chat, csrf, FIRST)
    print("PASS: initial live stream, native skill read and matching persisted transcript; " + json.dumps(stats))
    # Operator manages process lifetimes, no subprocess or secret environment reads.
    confirm("In a separate terminal STOP both gateway and native tutor (preserve volumes/home). "
            "Verify the tutor is stopped. Type BOTH STOPPED: ", "BOTH STOPPED")
    require(not edge.available(), "Gateway still responds; restart evidence is insufficient.")
    if edge.native_port is not None:
        require(edge.listener_closed(edge.port) and edge.listener_closed(edge.native_port),
                "One or both Windows listeners remain open; restart evidence is insufficient.")
        print("PASS: gateway and native listeners both closed.")
    else:
        print("PASS: gateway outage observed; native stop attested by operator.")
    confirm("Restart both services with the SAME state/config, wait for readiness. "
            "Type BOTH RESTARTED: ", "BOTH RESTARTED")
    deadline = time.monotonic() + 60
    while not edge.available() and time.monotonic() < deadline:
        time.sleep(1)
    require(edge.available(), "Gateway did not recover.")
    if edge.native_port is not None:
        require(edge.native_available(), "Native API did not recover.")
    verify_login(edge, username)  # same cookies; no replacement login
    require(preflight(edge, args.provider, args.model) == selection, "Model selection changed across restart.")
    require(snapshot(edge, chat, sid) == (bound, rows), "Persisted native transcript or gateway binding changed.")
    prior_trace = native_trace(edge, sid, rows[-1]["id"])
    require(trace_skill_read(prior_trace) and trace_model_output(prior_trace),
            "Native model/skill trace did not survive restart.")
    print("PASS: same authenticated gateway/native session, pinned skill binding and exact transcript after restart.")
    confirm("Send one synthetic follow-up to the SAME conversation? Type FOLLOW UP: ", "FOLLOW UP")
    csrf = edge.json("shell", "/gateway/auth/csrf")["csrfToken"]
    sid2, bound2, _, stats = check_turn(edge, chat, csrf, FOLLOWUP, rows, sid)
    require(sid2 == sid and bound2 == bound, "Follow-up changed native session or skill version.")
    print("PASS: follow-up streamed and appended to same native transcript; " + json.dumps(stats))
    print("LIVE TRANSPORT/PERSISTENCE CHECK PASSED (" + args.deployment + "); "
          "operator must separately record pedagogical quality and actual restart evidence. Not full parity.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CheckFailed as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        sys.exit(1)
    except (Exception, KeyboardInterrupt) as exc:
        # Never print raw provider/HTTP error, response, trace, cookie or password.
        print("FAIL: acceptance stopped (" + type(exc).__name__ + "); do not retry a turn blindly.", file=sys.stderr)
        sys.exit(1)

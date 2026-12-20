"""Native DeepTutor v2 turn and prompt-only starter adapter.

Only receives a gateway-verified native session token. It does not relay
arbitrary URLs, provider keys, or HTTP/WebSocket headers from the browser.
DeepTutor remains the authoritative transcript, tool and model runtime.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from websockets.asyncio.client import connect

from merge_contracts import parse_invocation

SOCRATIC_COMMIT = "469868f4489cbdbe178c775a0af05bb6bef63689"
SOCRATIC_VERSION = "git:" + SOCRATIC_COMMIT
SOCRATIC_NATIVE = "merge-socratic-tutor-" + SOCRATIC_COMMIT[:12]
SOCRATIC_DESCRIPTION = "Teach through Socratic questions, diagnosis, guided practice and mastery review."
SOCRATIC_PREFIX = f"Use the installed {SOCRATIC_NATIVE} skill for this turn. Read its guidance with read_skill before answering.\n\n"
SOCRATIC_BLOB = "93bb7befeb73c41b4354175f9ef765547d4f3506"
LICENSE_BLOB = "cb7afe58fa6a98b61f7a572e3318b98c28f91955"
SOURCE_ROOT = "https://raw.githubusercontent.com/janestreet/agent_skills/" + SOCRATIC_COMMIT + "/"
MANIFEST = {"id": "socratic-tutor", "name": "socratic-tutor",
            "description": SOCRATIC_DESCRIPTION, "commands": [], "auto_activate": True}


class TutorUnavailable(RuntimeError):
    pass


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def prompt_body(content: str) -> str:
    """Strip a verified starter's frontmatter, not a general YAML parser."""
    content = content.replace("\r\n", "\n")
    if content.startswith("---\n"):
        _, separator, body = content[4:].partition("\n---\n")
        if not separator:
            raise TutorUnavailable("Invalid starter metadata.")
        return body.strip()
    return content.strip()


def ordinary_message(text: str, active: bool) -> tuple[str, bool]:
    """Intercept known starter invocation; preserve unrelated slash text."""
    result = parse_invocation(text, [MANIFEST])
    selected = bool(result and result["mode"] == "explicit")
    if selected:
        text = re.sub(r"^\s*(?:/socratic-tutor|use\s+socratic-tutor)(?:\s+|$)", "", text,
                      count=1, flags=re.I).strip()
        if not text:
            text = "Begin a Socratic tutoring session."
    if active or selected:
        # The native skill remains read-on-demand, not globally always-on.
        # Explicitly request its real read_skill tool each turn, including short
        # answers to previous questions. No privileged instruction injection.
        text = SOCRATIC_PREFIX + text
    return text, active or selected


class DeepTutorClient:
    def __init__(self, origin: str, native_token: str, *, transport=None, connector=connect):
        parsed = urlsplit(origin)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username
                or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise ValueError("invalid configured DeepTutor origin")
        if not native_token or not re.fullmatch(r"[A-Za-z0-9._~-]+", native_token):
            raise TutorUnavailable("Sign in to DeepTutor first.")
        self.origin = origin.rstrip("/")
        self.ws_origin = ("wss://" if parsed.scheme == "https" else "ws://") + parsed.netloc
        self.token = native_token
        self.transport = transport
        self.connector = connector

    def http(self):
        return httpx.AsyncClient(base_url=self.origin, headers={"Authorization": "Bearer " + self.token},
                                 timeout=15.0, follow_redirects=False, transport=self.transport, trust_env=False)

    async def verify(self, client):
        status = await client.get("/api/auth/status")
        if status.status_code != 200:
            raise TutorUnavailable("DeepTutor sign-in could not be verified.")
        row = status.json()
        if row.get("enabled") is not True or row.get("authenticated") is not True:
            raise TutorUnavailable("A verified DeepTutor session is required.")

    async def history(self, native_session_id: str | None):
        if native_session_id is None:
            return []
        async with self.http() as client:
            await self.verify(client)
            response = await client.get("/api/sessions/" + native_session_id)
            if response.status_code != 200:
                raise TutorUnavailable("The linked conversation is unavailable.")
            rows = response.json().get("messages", [])
            # Native transcript only; never return internal tool traces, metadata
            # or secrets. Display text as text, not executable HTML.
            return [{"id": row["id"], "role": row["role"], "content": (
                        row["content"].removeprefix(SOCRATIC_PREFIX) if row["role"] == "user" else row["content"])}
                    for row in rows if row.get("role") in ("user", "assistant")
                    and isinstance(row.get("content"), str)]

    async def ensure_starter(self, body: str):
        async with self.http() as client:
            await self.verify(client)
            path = "/api/skills/" + SOCRATIC_NATIVE
            existing = await client.get(path)
            if existing.status_code == 404:
                created = await client.post("/api/skills/create", json={
                    "name": SOCRATIC_NATIVE, "description": SOCRATIC_DESCRIPTION,
                    "content": body, "tags": [],
                })
                if created.status_code not in (200, 201, 409):
                    raise TutorUnavailable("Could not install the selected skill in DeepTutor.")
                existing = await client.get(path)
            if existing.status_code != 200 or prompt_body(existing.json().get("content", "")) != body.strip():
                raise TutorUnavailable("The native skill does not match its reviewed version.")

    async def open_native(self, row, bindings, internal_secret):
        async with self.http() as client:
            await self.verify(client)
            response=await client.post("/internal/camus/skill-chat",json={"chatId":row["chatId"],
                "nativeSessionId":row.get("nativeSessionId"),"bindings":bindings},
                headers={"X-Gateway-Internal-Secret":internal_secret})
            if response.status_code!=200:raise TutorUnavailable("The linked native conversation could not open.")
            value=response.json()
            sid=value.get("nativeSessionId")
            if not isinstance(sid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}",sid):raise TutorUnavailable("Invalid native conversation.")
            if row.get("nativeSessionId") and row["nativeSessionId"]!=sid:raise TutorUnavailable("Native conversation changed.")
            return sid

    async def stream(self, *, text: str, active: bool, native_session_id: str | None, before_send=None):
        ordinary, use_skill = ordinary_message(text, active)
        async with self.http() as client:
            await self.verify(client)
            if native_session_id:
                exists = await client.get("/api/sessions/" + native_session_id)
                if exists.status_code != 200:
                    raise TutorUnavailable("The linked conversation is unavailable; no replacement was created.")
        command = {"type": "start_turn", "protocol_version": "2.0", "content": ordinary,
                   "capability": "chat", "client_submission_id": uuid4().hex,
                   "skills": [SOCRATIC_NATIVE] if use_skill else []}
        if native_session_id:
            command["session_id"] = native_session_id
        # Native auth reads the cookie, not the query string; avoid token URLs.
        async with self.connector(self.ws_origin + "/ws", additional_headers={"Cookie": "dt_token=" + self.token},
                                  proxy=None, open_timeout=10, max_size=8 * 1024 * 1024) as ws:
            if before_send is not None:
                before_send()
            await ws.send(json.dumps(command))
            async with asyncio.timeout(300):
                async for raw in ws:
                    event = json.loads(raw)
                    kind = event.get("type")
                    if event.get("protocol_version") != "2.0":
                        raise TutorUnavailable("Unexpected tutor protocol.")
                    if kind == "session":
                        sid = event.get("metadata", {}).get("session_id") or event.get("session_id")
                        if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", sid):
                            raise TutorUnavailable("Unexpected tutor session identifier.")
                        if native_session_id and sid != native_session_id:
                            raise TutorUnavailable("Tutor returned a different conversation.")
                        native_session_id = sid
                        yield {"type": "session", "sessionId": sid}
                    elif kind == "content" and isinstance(event.get("content"), str):
                        yield {"type": "content", "content": event["content"]}
                    elif kind == "tool_call" or kind == "tool_result":
                        # Do not forward tool data (may contain private material).
                        # Preserve an evidence signal only for explicit native skill read.
                        yield {"type": "activity", "kind": kind}
                    elif kind == "done":
                        status = event.get("metadata", {}).get("status")
                        yield {"type": "done", "status": status}
                        return
                    elif kind in ("error", "protocol_error"):
                        # Non-admin admission can reject before a turn starts;
                        # an admin may instead get a persisted failed turn.
                        # Never expose raw native exception text.
                        if kind == "protocol_error" and event.get("error_code") == "no_llm_access":
                            yield {"type": "error", "code": "model_unavailable",
                                   "message": "No usable model is configured. Open Model settings to configure one, then try again."}
                        elif kind == "error" and event.get("content") == "No active LLM model is configured. Please set it in Settings > Language models.":
                            # Pinned native LLMConfigError text, matched exactly;
                            # a session may already have been assigned here.
                            yield {"type": "error", "code": "model_not_configured",
                                   "message": "No model is configured. Open Model settings, then return to this conversation."}
                        else:
                            yield {"type": "error", "message": "DeepTutor could not complete this reply. Check model settings and try again."}
                        return
                    elif kind == "wait_for_input":
                        yield {"type": "error", "message": "This turn needs an answer in the native tutor conversation."}
                        return
            raise TutorUnavailable("Tutor stream closed before completion.")


async def fetch_socratic():
    """Fetch only the two immutable reviewed Git blobs, with no auth headers."""
    bodies = []
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False, trust_env=False) as client:
        for path, expected in (("socratic-tutor/SKILL.md", SOCRATIC_BLOB), ("LICENSE.md", LICENSE_BLOB)):
            async with client.stream("GET", SOURCE_ROOT + path) as response:
                response.raise_for_status()
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > 128 * 1024:
                        raise TutorUnavailable("Starter source exceeded its expected size.")
                if git_blob(bytes(chunks)) != expected:
                    raise TutorUnavailable("Starter source did not match the reviewed Git blob.")
                bodies.append(bytes(chunks))
    return bodies[0], bodies[1]

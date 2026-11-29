"""Synthetic native protocol fixture; no model or provider invocation."""
import asyncio
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app import create_app
from identity import GatewayConfig, hash_password
from deeptutor_client import DeepTutorClient, SOCRATIC_NATIVE, SOCRATIC_PREFIX, git_blob, ordinary_message
from skill_chats import SkillChats, RevisionConflict

ORIGIN = "http://shell.localhost:8080"
SOURCE = b"---\nname: socratic-tutor\ndescription: Test fixture\n---\nAsk one question.\n"
NOTICE = b"Fixture notice only; not upstream license."


class NativeFixture:
    """Test double at native boundary, not a model or native backend."""
    def __init__(self):
        self.installed = None
        self.messages = []
        self.session_id = "unified_test_1"
        self.commands = []

    def http(self, request):
        assert request.headers["Authorization"] == "Bearer fixture-token"
        path = request.url.path
        if path == "/api/auth/status":
            return httpx.Response(200, json={"enabled": True, "authenticated": True})
        if path == "/api/skills/create":
            self.installed = json.loads(request.content)["content"]
            return httpx.Response(200, json={})
        if path == "/api/skills/" + SOCRATIC_NATIVE:
            return (httpx.Response(404) if self.installed is None else
                    httpx.Response(200, json={"content": self.installed}))
        if path == "/api/sessions/" + self.session_id:
            return httpx.Response(200, json={"messages": self.messages})
        return httpx.Response(404)

    def connect(self, url, **kwargs):
        assert url == "ws://127.0.0.1:8001/ws"
        assert kwargs["additional_headers"] == {"Cookie": "dt_token=fixture-token"}
        fixture = self

        class Socket:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def send(self, raw):
                command = json.loads(raw)
                fixture.commands.append(command)
                assert command["skills"] == [SOCRATIC_NATIVE]
                assert command["content"].startswith(SOCRATIC_PREFIX)
                fixture.messages.extend([
                    {"id": len(fixture.messages) + 1, "role": "user", "content": command["content"]},
                    {"id": len(fixture.messages) + 2, "role": "assistant", "content": "Fixture question?"},
                ])

            async def __aiter__(self):
                for event in (
                    {"type": "session", "metadata": {"session_id": fixture.session_id}},
                    {"type": "content", "content": "Fixture "},
                    {"type": "content", "content": "question?"},
                    {"type": "done", "metadata": {"status": "completed"}},
                ):
                    yield json.dumps({"protocol_version": "2.0", **event})

        return Socket()

    def client(self, origin, token):
        return DeepTutorClient(origin, token, transport=httpx.MockTransport(self.http),
                               connector=self.connect)


class ChatTests(unittest.TestCase):
    def test_gateway_chat_install_stream_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = GatewayConfig(
                allowed_origins=(ORIGIN,), authority_origin=ORIGIN,
                local_username="fixture", local_subject="fixture-owner",
                password_verifier=hash_password("fixture-password"),
                session_secret=b"x" * 32, state_dir=Path(tmp),
                internal_secret="y" * 40, issuer=ORIGIN + "/gateway/auth",
                deeptutor_api_origin="http://127.0.0.1:8001",
                deeptutor_sync_login=True, dev_http=True)
            native = NativeFixture()
            with patch("app.deeptutor_native_login", new=AsyncMock(return_value="fixture-token")), \
                 patch("chat_api.fetch_socratic", new=AsyncMock(return_value=(SOURCE, NOTICE))), \
                 patch("chat_api.SOCRATIC_BLOB", git_blob(SOURCE)), \
                 patch("chat_api.LICENSE_BLOB", git_blob(NOTICE)), \
                 patch("chat_api.DeepTutorClient", side_effect=native.client):
                app = create_app(config)
                with TestClient(app, base_url=ORIGIN) as client:
                    self.assertEqual(client.get("/gateway/skill-chats").status_code, 401)
                    csrf = client.get("/gateway/auth/csrf").json()["csrfToken"]
                    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
                    login = client.post("/gateway/auth/login", json={"username": "fixture", "password": "fixture-password"}, headers=headers)
                    self.assertEqual(login.status_code, 200, login.text)
                    headers["X-CSRF-Token"] = login.json()["csrfToken"]
                    self.assertEqual(client.post("/gateway/skill-chats/socratic", json={}).status_code, 403)
                    started = client.post("/gateway/skill-chats/socratic", json={}, headers=headers)
                    self.assertEqual(started.status_code, 200, started.text)
                    chat = started.json()
                    chat_id = chat["chatId"]
                    self.assertEqual(chat["bindings"][0]["status"], "active")
                    url = "/gateway/skill-chats/" + chat_id
                    sent = client.post(url + "/messages", json={"text": "/socratic-tutor calculus"}, headers=headers)
                    self.assertEqual(sent.status_code, 200, sent.text)
                    events = [json.loads(line) for line in sent.text.splitlines()]
                    self.assertEqual([e["type"] for e in events], ["session", "content", "content", "done"])
                    self.assertEqual(native.commands[0]["content"], SOCRATIC_PREFIX + "calculus")
                    self.assertEqual(client.get(url).json()["messages"][0]["content"], "calculus")
                    cookies = dict(client.cookies)
                with TestClient(create_app(config), base_url=ORIGIN, cookies=cookies) as restarted:
                    recovered = restarted.get(url).json()
                    self.assertEqual(recovered["nativeSessionId"], native.session_id)
                    self.assertEqual(recovered["bindings"], chat["bindings"])
                    self.assertEqual(recovered["messages"][1]["content"], "Fixture question?")
                    csrf = restarted.get("/gateway/auth/csrf").json()["csrfToken"]
                    sent = restarted.post(url + "/messages", json={"text": "my answer"},
                                          headers={"Origin": ORIGIN, "X-CSRF-Token": csrf})
                    self.assertEqual(sent.status_code, 200, sent.text)
                    self.assertEqual(native.commands[-1]["session_id"], native.session_id)
                    self.assertEqual(native.commands[-1]["content"], SOCRATIC_PREFIX + "my answer")

    def test_native_session_mapping_cannot_switch(self):
        with tempfile.TemporaryDirectory() as root:
            chats = SkillChats(Path(root))
            row = chats.create("owner", "personal")
            chat_id = row["chatId"]
            chats.bind_upstream_session("owner", "personal", chat_id, "unified_123")
            self.assertEqual(SkillChats(Path(root)).get("owner", "personal", chat_id)["nativeSessionId"], "unified_123")
            with self.assertRaises(RevisionConflict):
                chats.bind_upstream_session("owner", "personal", chat_id, "another")
            with self.assertRaises(ValueError):
                chats.bind_upstream_session("owner", "personal", chat_id, "../escape")

    def test_intercept_only_recognized_command(self):
        self.assertEqual(ordinary_message("/native-command x", False), ("/native-command x", False))
        self.assertEqual(ordinary_message("use socratic-tutor fractions", False),
                         (SOCRATIC_PREFIX + "fractions", True))

    def test_native_error_mapping_does_not_leak_details(self):
        async def check(raw_event, expected):
            fixture = NativeFixture()

            class RejectedSocket:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def send(self, raw):
                    pass

                async def __aiter__(self):
                    yield json.dumps({"protocol_version": "2.0", **raw_event})

            client = DeepTutorClient("http://127.0.0.1:8001", "fixture-token",
                                     transport=httpx.MockTransport(fixture.http),
                                     connector=lambda *args, **kwargs: RejectedSocket())
            events = [event async for event in client.stream(text="fixture", active=True,
                                                            native_session_id=None)]
            self.assertEqual(events, [expected])

        asyncio.run(check(
            {"type": "protocol_error", "error_code": "no_llm_access", "message": "private fixture detail"},
            {"type": "error", "code": "model_unavailable",
             "message": "No usable model is configured. Open Model settings to configure one, then try again."},
        ))
        asyncio.run(check(
            {"type": "error", "content": "private fixture detail"},
            {"type": "error", "message": "DeepTutor could not complete this reply. Check model settings and try again."},
        ))
        asyncio.run(check(
            {"type": "error", "content": "No active LLM model is configured. Please set it in Settings > Language models."},
            {"type": "error", "code": "model_not_configured",
             "message": "No model is configured. Open Model settings, then return to this conversation."},
        ))


if __name__ == "__main__":
    unittest.main()

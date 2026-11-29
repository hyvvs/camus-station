"""Synthetic loopback fixtures only; no native server/provider calls."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import unittest
from unittest.mock import patch

import check_live_socratic as h


def fixture_settings():
    settings = {"catalog": {"services": {
        "llm": {"active_profile_id": "fixture-profile", "active_model_id": "fixture-id",
                "profiles": [{"id": "fixture-profile", "models": [{"id": "fixture-id", "model": "fixture-model"}]}]},
        "task": {"mode": "inherit", "overrides": {}},
    }}, "providers": {"llm": [{"value": "fixture-provider", "auth_mode": "api_key"}]}}
    options = {"active": {"profile_id": "fixture-profile", "model_id": "fixture-id"},
               "options": [{"profile_id": "fixture-profile", "model_id": "fixture-id",
                            "provider": "fixture-provider", "model": "fixture-model", "is_active_default": True}]}
    return settings, options


def trace_events():
    return [
        {"type": "tool_call", "content": "read_skill",
         "metadata": {"tool_call_id": "tc", "args": {"name": h.NATIVE_SKILL}}},
        {"type": "tool_result", "metadata": {"tool": "read_skill", "tool_call_id": "tc",
          "tool_metadata": {"skill": h.NATIVE_SKILL, "file": "SKILL.md", "char_count": 42}}},
        {"type": "content", "content": "Fixture question?",
         "metadata": {"trace_kind": "llm_chunk", "call_id": "model-call"}},
        {"type": "progress", "metadata": {"trace_kind": "call_status", "call_state": "complete",
                                          "call_id": "model-call", "content_chars": 17}},
    ]


class MechanicsTests(unittest.TestCase):
    def test_default_cannot_call_network(self):
        with patch.object(h, "Edge", side_effect=AssertionError("network constructed")):
            self.assertEqual(h.main([]), 2)

    def test_model_preflight_exact_non_oauth(self):
        settings, options = fixture_settings()
        self.assertEqual(h.selected_model(settings, options, "fixture-provider", "fixture-model"),
                         ("fixture-profile", "fixture-id"))
        mutations = [
            lambda s, o: s["catalog"]["services"]["llm"].update(active_model_id=None),
            lambda s, o: o.update(active=None),
            lambda s, o: s["providers"]["llm"][0].update(auth_mode="oauth"),
            lambda s, o: s["catalog"]["services"]["task"].update(mode="profiles"),
            lambda s, o: s["catalog"]["services"]["task"].update(overrides={"session_title": {"mode": "reference"}}),
            lambda s, o: o["options"][0].update(provider="different-provider"),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                s, o = deepcopy(settings), deepcopy(options)
                mutate(s, o)
                with self.assertRaises(h.CheckFailed):
                    h.selected_model(s, o, "fixture-provider", "fixture-model")
        with self.assertRaises(h.CheckFailed):
            h.selected_model(settings, options, "fixture-provider", "different-model")

    def test_incremental_stream_fails_buffering_error_and_session_replacement(self):
        rows = [
            ({"type": "session", "sessionId": "fixture-session"}, 0),
            ({"type": "content", "content": "Fixture "}, 1),
            ({"type": "content", "content": "question?"}, 1.2),
            ({"type": "done", "status": "completed"}, 1.3),
        ]
        self.assertEqual(h.consume_stream(rows)[:2], ("fixture-session", "Fixture question?"))
        with self.assertRaises(h.CheckFailed):
            h.consume_stream([(e, 1) for e, _ in rows])
        with self.assertRaises(h.CheckFailed):
            h.consume_stream(rows[:-1])
        with self.assertRaises(h.CheckFailed):
            h.consume_stream(rows[:-1] + [({"type": "error"}, 1.3)])
        with self.assertRaises(h.CheckFailed):
            h.consume_stream(rows, "different-session")
        with self.assertRaises(h.CheckFailed):
            h.consume_stream(rows + [({"type": "content", "content": "late"}, 2)])

    def test_specific_native_read_and_model_trace(self):
        events = trace_events()
        self.assertTrue(h.trace_skill_read(events))
        self.assertTrue(h.trace_model_output(events))
        self.assertFalse(h.trace_skill_read(events[1:]))
        self.assertFalse(h.trace_model_output(events[:-1]))
        events[1]["metadata"]["tool_metadata"]["skill"] = "wrong-skill"
        self.assertFalse(h.trace_skill_read(events))
        events = trace_events()
        events[1]["metadata"]["success"] = False
        self.assertFalse(h.trace_skill_read(events))

    def test_transcript_projection_preserves_ids_and_strips_only_native_prefix(self):
        native = [{"id": 1, "role": "user", "content": h.PREFIX + "input"},
                  {"id": 2, "role": "assistant", "content": "answer"}]
        self.assertEqual(h.projected(native, native=True)[0]["content"], "input")
        with self.assertRaises(h.CheckFailed):
            h.projected(native + [native[0]], native=True)
        native[0]["content"] = "input"
        with self.assertRaises(h.CheckFailed):
            h.projected(native, native=True)


class FixtureState:
    def __init__(self):
        self.rows = []
        self.trace = {}
        self.bindings = [{"skillId": "socratic-tutor", "status": "active", "versionRef": "sha256:" + "a" * 64}]
        self.offline = False
        self.posts = 0
        self.session = "fixture-session"
        self.chat = "fixture-chat"
        self.buffered = False


def handler_for(state):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send_json(self, value, code=200, headers=()):
            raw = json.dumps(value).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            host = self.headers.get("Host", "").split(":")[0]
            require_host = "shell.localhost" if self.path.startswith("/gateway/") else "tutor.localhost"
            if host != require_host:
                return self.send_json({}, 404)
            if state.offline:
                return self.send_json({}, 503)
            if self.path == "/gateway/health":
                return self.send_json({})
            if self.path == "/gateway/skill-chats/" + state.chat:
                return self.send_json({"chatId": state.chat, "nativeSessionId": state.session,
                    "bindings": state.bindings, "messages": h.projected(state.rows, native=True)})
            if self.path == "/api/sessions/" + state.session:
                return self.send_json({"id": state.session, "status": "completed", "messages": state.rows})
            if "/messages/" in self.path and "/events?" in self.path:
                mid = int(self.path.split("/messages/")[1].split("/")[0])
                events = state.trace[mid]
                # Deliberately paginated.
                after = int(self.path.split("after_seq=")[1].split("&")[0])
                page = events[after:after + 2]
                last = after + len(page)
                return self.send_json({"session_id": state.session, "message_id": mid,
                    "turn_id": "fixture-turn", "events": page, "last_seq": len(events),
                    "complete": last == len(events), "next_seq": None if last == len(events) else last})
            if self.path == "/api/settings":
                return self.send_json(fixture_settings()[0])
            if self.path == "/api/settings/llm-options":
                return self.send_json(fixture_settings()[1])
            return self.send_json({}, 404)

        def do_POST(self):
            if (self.path != "/gateway/skill-chats/" + state.chat + "/messages"
                    or self.headers.get("X-CSRF-Token") != "fixture-csrf"
                    or self.headers.get("Origin") != f"http://shell.localhost:{self.server.server_port}"):
                return self.send_json({}, 403)
            state.posts += 1
            incoming = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            mid = len(state.rows) + 1
            state.rows.extend([
                {"id": mid, "role": "user", "content": h.PREFIX + incoming["text"]},
                {"id": mid + 1, "role": "assistant", "content": "Fixture question?"},
            ])
            state.trace[mid + 1] = [{**e, "seq": i} for i, e in enumerate(trace_events(), 1)]
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                for i, event in enumerate([
                    {"type": "session", "sessionId": state.session},
                    {"type": "activity", "kind": "tool_call"},
                    {"type": "content", "content": "Fixture "},
                    {"type": "content", "content": "question?"},
                    {"type": "done", "status": "completed"},
                ]):
                    if i == 3 and not state.buffered:
                        time.sleep(0.12)
                    line = json.dumps(event).encode() + b"\n"
                    self.wfile.write(f"{len(line):X}\r\n".encode() + line + b"\r\n")
                    self.wfile.flush()
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

    return Handler


class SyntheticHTTPTests(unittest.TestCase):
    def setUp(self):
        self.state = FixtureState()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.state))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.edge = h.Edge(self.server.server_port)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def test_synthetic_stream_transcript_and_followup(self):
        self.assertEqual(h.preflight(self.edge, "fixture-provider", "fixture-model"),
                         ("fixture-profile", "fixture-id"))
        sid, bindings, rows, stats = h.check_turn(self.edge, self.state.chat, "fixture-csrf", h.FIRST)
        self.assertEqual(stats["content_events"], 2)
        self.assertGreaterEqual(stats["content_span_seconds"], h.MIN_STREAM_GAP)
        self.state.offline = True
        self.assertFalse(self.edge.available())
        self.state.offline = False
        self.assertTrue(self.edge.available())
        self.assertEqual(h.snapshot(self.edge, self.state.chat, sid), (bindings, rows))
        _, _, after, _ = h.check_turn(self.edge, self.state.chat, "fixture-csrf", h.FOLLOWUP, rows, sid)
        self.assertEqual(len(after), 4)
        self.assertEqual(self.state.posts, 2)

    def test_no_retry_after_failed_stream_check(self):
        self.state.buffered = True
        with self.assertRaises(h.CheckFailed):
            h.check_turn(self.edge, self.state.chat, "fixture-csrf", h.FIRST)
        self.assertEqual(self.state.posts, 1)

    def test_windows_direct_native_routing_does_not_send_gateway_cookies(self):
        state = {}

        class NativeHandler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                state["path"] = self.path
                state["cookie"] = self.headers.get("Cookie")
                raw = b'{"enabled":true,"authenticated":true}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        native = ThreadingHTTPServer(("127.0.0.1", 0), NativeHandler)
        thread = threading.Thread(target=native.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(native.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(native.shutdown)
        edge = h.Edge(self.server.server_port, native.server_port)
        edge.cookies["tutor"].update({"gateway": "fixture-gateway", "dt_token": "fixture-native"})
        self.assertTrue(edge.json("tutor", "/api/auth/status")["authenticated"])
        self.assertEqual(state["path"], "/api/auth/status")
        self.assertEqual(state["cookie"], "dt_token=fixture-native")
        self.assertTrue(edge.available())
        self.assertFalse(edge.listener_closed(native.server_port))


if __name__ == "__main__":
    unittest.main()

"""Deterministic model protocol, only for isolated no-egress workbench tests.

This is not model-quality acceptance. No owner text or provider is involved.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
import time

state = {"mode": "edit", "calls": 0}
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, body, status=200, kind="application/json"):
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def authorized(self):
        if self.headers.get("Authorization") == "Bearer synthetic-fixture-key":
            return True
        self.reply({"error": "Unauthorized"}, 401)
        return False

    def do_GET(self):
        if not self.authorized():
            return
        if self.path == "/v1/models":
            self.reply({"object": "list", "data": [{"id": "study-model", "object": "model", "owned_by": "synthetic"}]})
        elif self.path == "/_control":
            with lock:
                self.reply(dict(state))
        else:
            self.reply({"error": "Not found"}, 404)

    def do_POST(self):
        if not self.authorized():
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > 2 * 1024 * 1024:
            return self.reply({"error": "Too large"}, 413)
        body = json.loads(self.rfile.read(length))
        if self.path == "/_control":
            assert body.get("mode") in ("edit", "slow", "empty", "group", "group_slow", "failure")
            with lock:
                state["mode"] = body["mode"]
            return self.reply({"ok": True})
        if self.path != "/v1/chat/completions":
            return self.reply({"error": "Not found"}, 404)
        with lock:
            state["calls"] += 1
            mode = state["mode"]
        if mode == "failure":
            return self.reply({"error": {"message": "Controlled provider failure; saved records stay unchanged.", "type": "fixture_failure"}}, 401)
        prompt = "\n".join(str(m.get("content", "")) for m in body.get("messages", []))
        duplicate_lines = re.findall(r"^\s*(\d+): -.*CAMUS_MEMORY_DUPLICATE", prompt, re.M)
        edits = [{"op": "delete", "line_start": int(duplicate_lines[-1]), "line_end": int(duplicate_lines[-1]), "reason": "Controlled duplicate removal"}] if len(duplicate_lines) > 1 and mode != "empty" else []
        content = json.dumps({"edits": edits, "facts": []})
        if mode.startswith("group"):
            content = "CAMUS_GROUP_REPLY\n\nCompare the claim with its evidence, then consider a counterexample.\n\n- Keep the original source.\n- Explain what would change your conclusion.\n\nLearner-authored DeepTutor wording remains unchanged."
        base = {"id": "chatcmpl-memory-fixture", "object": "chat.completion", "created": int(time.time()), "model": "study-model"}
        if not body.get("stream"):
            return self.reply({**base, "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}]})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            chunks = [content[:1], content[1:]]
            for i, part in enumerate(chunks):
                if i:
                    time.sleep(20 if mode == "slow" else 5 if mode == "group_slow" else 0.1)
                chunk = {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}]}
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                self.wfile.flush()
            self.wfile.write(("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}) + "\n\ndata: [DONE]\n\n").encode())
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


ThreadingHTTPServer(("0.0.0.0", 9001), Handler).serve_forever()

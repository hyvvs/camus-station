"""Synthetic OpenAI-compatible model ONLY for the disposable acceptance stack."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Event, Lock
import io,json,time,wave
from urllib.parse import parse_qs,urlsplit

def audio_sample():
    buf=io.BytesIO()
    with wave.open(buf,'wb') as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(16000)
        sound.writeframes(bytes(3200))
    return buf.getvalue()

PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
VIDEO_URL="http://model-fixture:9001/result.mp4"
VIDEO_PATHS=("/v1/contents/generations/tasks","/api/v3/contents/generations/tasks")

class ProviderSwitch:
    """Hold the two real work requests while the browser changes the default.

    Use the disposable model's existing grading transport for synchronization
    so the fixture needs no host port, database or production test endpoints.
    """
    def __init__(self):
        self.arrivals = []
        self.lock = Lock()
        self.release = Event()
        self.media_release = Event()
        self.asr_release = Event()
        self.media = []

    def record_media(self, kind, payload, alternate):
        if b"TESTHOLD" not in payload and b"TESTNEXT" not in payload:
            return
        with self.lock:
            self.media.append(kind + (":alternate" if alternate else ":primary"))
        gate = self.asr_release if kind == "asr" else self.media_release
        if b"TESTHOLD" in payload and not gate.wait(20):
            raise TimeoutError("Media switch was not released")

    def reply(self, prompt, provider):
        if "CAMUS_PROVIDER_GRADE MEDIA" in prompt:
            if "MEDIA FINISH ASR" in prompt or "MEDIA RELEASE" in prompt:
                self.asr_release.set()
            if "MEDIA RELEASE" in prompt:
                self.media_release.set()
            with self.lock:
                return json.dumps(sorted(self.media))
        if "CAMUS_PROVIDER_GRADE STATUS" in prompt or "CAMUS_PROVIDER_GRADE RELEASE" in prompt:
            if "CAMUS_PROVIDER_GRADE RELEASE" in prompt:
                self.release.set()
            with self.lock:
                return json.dumps(sorted(self.arrivals))
        if "CAMUS_PROVIDER_TURN HOLD" in prompt or "CAMUS_PROVIDER_GRADE HOLD" in prompt:
            with self.lock:
                source = "grade" if "CAMUS_PROVIDER_GRADE HOLD" in prompt else "partner"
                self.arrivals.append(source + ":" + provider)
            if not self.release.wait(35):
                return "Provider switch timed out"
        return "Selected " + provider


class Handler(BaseHTTPRequestHandler):
    switch = ProviderSwitch()
    permission_requests = set()
    def log_message(self,*args):pass
    def send(self,value,status=200,kind="application/json"):
        raw=value if isinstance(value,bytes) else (value.encode() if isinstance(value,str) else json.dumps(value).encode())
        self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path=="/result.mp4":
            # Byte transport sentinel only. Video decoding has a separate test.
            return self.send(b"camus-test-video-result",kind="video/mp4")
        url=urlsplit(self.path)
        if url.path=="/search" and parse_qs(url.query).get("q")==["offline optics"]:
            return self.send({"error":"fixture-private-search-detail"},503)
        if url.path=="/search" and parse_qs(url.query).get("q")==["optics"]:
            return self.send({"results":[{"title":"Optics","url":"https://example.test/optics","content":"Saffron beacon","engine":"local"}]})
        prefix, _, task = self.path.rpartition("/")
        if prefix in VIDEO_PATHS and task in {"switch-primary", "switch-alternate"}:
            expected = "synthetic-fixture-key" if task == "switch-primary" else "synthetic-alternate-key"
            if self.headers.get("Authorization") != "Bearer " + expected:
                return self.send({"error":"Polling provider changed"},401)
            return self.send({"id":task,"status":"succeeded","content":{"video_url":VIDEO_URL}})
        if prefix in VIDEO_PATHS and task in {"local-render", "local-failed", "local-cancelled", "local-pending"}:
            if self.headers.get("Authorization")!="Bearer synthetic-fixture-key":
                return self.send({"error":"Unauthorized"},401)
            if task == "local-pending":
                return self.send({"id":task,"status":"running"})
            if task != "local-render":
                return self.send({"id":task,"status":task.removeprefix("local-"),
                                  "error":{"message":"fixture-private-render-detail"}})
            return self.send({"id":task,"status":"succeeded","content":{"video_url":VIDEO_URL}})
        if self.headers.get("Authorization") not in {"Bearer synthetic-fixture-key", "Bearer synthetic-alternate-key"}:
            return self.send({"error":"Unauthorized"},401)
        if self.path=="/v1/models":self.send({"object":"list","data":[{"id":"study-model","object":"model","owned_by":"synthetic"}]})
        else:self.send({"error":"Not found"},404)
    def do_POST(self):
        alternate = (self.path in ("/v1/chat/completions", "/v1/audio/transcriptions",
                                  "/v1/audio/speech", "/v1/images/generations", *VIDEO_PATHS) and
                     self.headers.get("Authorization") == "Bearer synthetic-alternate-key")
        if not alternate and self.headers.get("Authorization")!="Bearer synthetic-fixture-key":
            return self.send({"error":"Unauthorized"},401)
        if self.path=="/v1/audio/transcriptions":
            raw=self.rfile.read(int(self.headers['Content-Length']))
            if b"RIFF" not in raw or b'name="file"' not in raw:
                return self.send({"error":"Missing audio"},400)
            self.switch.record_media("asr", raw, alternate)
            if b"TEST_DENIED" in raw:
                return self.send({"error":{"message":"fixture-private-transcription-detail"}},401)
            return self.send({"text":"Saffron beacon","duration":0.1,"language":"en","segments":[]})
        if self.path in (*VIDEO_PATHS,"/v1/audio/speech","/v1/images/generations"):
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if not data.get("model") or "Saffron" not in json.dumps(data):
                return self.send({"error":"Missing model or test input"},400)
            payload = json.dumps(data).encode()
            kind = "video" if self.path in VIDEO_PATHS else "tts" if self.path.endswith("/speech") else "image"
            self.switch.record_media(kind, payload, alternate)
            if kind == "video" and (b"TESTHOLD" in payload or b"TESTNEXT" in payload):
                return self.send({"id":"switch-alternate" if alternate else "switch-primary"})
            if "TEST_DENIED" in json.dumps(data):
                return self.send({"error":{"message":"fixture-private-generation-detail"}},401)
            if self.path in VIDEO_PATHS:
                for state in ("failed", "cancelled", "pending"):
                    if "TEST_" + state.upper() in json.dumps(data):
                        return self.send({"id":"local-" + state})
                return self.send({"id":"local-render"})
            if self.path.endswith("/speech"):
                return self.send(audio_sample(),kind="audio/wav")
            return self.send({"data":[{"b64_json":PNG}]})
        if self.path=="/v1/embeddings":
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if data.get('model')!='notes-embedding':
                return self.send({"error":{"message":"Unknown embedding model"}},400)
            items=data['input']
            if isinstance(items,str):items=[items]
            def vector(item):
                # Stable orthogonal directions, independent of the random answer.
                text=str(item).casefold()
                terms=("saffron","indigo","cobalt","jasper","ochre")
                dim=next((i for i,t in enumerate(terms) if t in text),len(terms))
                return [float(i==dim) for i in range(32)]
            return self.send({"object":"list","model":data['model'],"data":[
                {"object":"embedding","index":i,"embedding":vector(v)}
                for i,v in enumerate(items)],"usage":{"prompt_tokens":4,"total_tokens":4}})
        if self.path!="/v1/chat/completions":return self.send({"error":"Not found"},404)
        length=int(self.headers.get("Content-Length",0))
        if length>2*1024*1024:return self.send({"error":"Too large"},413)
        raw=json.loads(self.rfile.read(length));text="Synthetic transport verification completed."
        inspected=json.dumps(raw.get("messages",[]))
        if "[Conversation skill selection]" in inspected:
            text="What do you already know about fractions?" if "<conversation_skill name=" in inspected else "Fractions describe equal parts of a whole."
        last_user=json.dumps(next((m.get("content","") for m in reversed(raw.get("messages",[])) if m.get("role")=="user"),""))
        if "CAMUS_PROVIDER_TURN" in last_user or "CAMUS_PROVIDER_GRADE" in last_user:
            label = "alternate" if alternate else "primary"
            if raw.get("model") != "study-model":
                return self.send({"error":"Unexpected lifecycle model"},400)
            if "CAMUS_PROVIDER_GRADE REFUSE" in last_user or "CAMUS_PROVIDER_TURN REFUSE" in last_user:
                return self.send({"error":{"message":"Synthetic provider rejected this request"}},401)
            text = self.switch.reply(last_user, label)
            if "CAMUS_PROVIDER_GRADE" in last_user:
                text = json.dumps({"score": 3, "comment": text})
        if "CONTINUOUS_SCROLL_ACCEPTANCE" in last_user:
            text="\n\n".join(f"Reading section {i+1}. A careful explanation builds understanding from evidence, examples, and questions before moving on to the next idea." for i in range(60))
        permission = next((str(m.get("content", "")) for m in reversed(raw.get("messages", [])) if m.get("role")=="user" and "CAMUS_NATIVE_PERMISSION_" in str(m.get("content", ""))), "")
        exported = any(m.get("role")=="tool" and "camus-permission-export" in str(m.get("tool_call_id", "")) for m in raw.get("messages", []))
        tool = None
        if "CAMUS_SOURCE_CHECK" in last_user:
            # The native agent may retrieve selected material before tool calling.
            # Only quote a value actually delivered in context, never a fixture key.
            import re
            match=re.search(r"Saffron beacon code is (LX[0-9A-F]{8})",inspected,flags=re.I)
            if match:
                text="The Saffron beacon code is "+match[1]+"."
            elif not any(m.get("role")=="tool" or m.get("tool_calls") for m in raw["messages"]) and any(t.get("function",{}).get("name")=="rag" for t in raw.get("tools",[])):
                tool={"index":0,"id":"camus-source","type":"function","function":{"name":"rag","arguments":json.dumps({"query":"Saffron beacon code","kb_name":"optics","source_path":"observations.pdf"})}}
            else:
                text="No matching passage."
        elif permission and permission not in self.permission_requests and not exported and any(t.get("function", {}).get("name")=="workspace_export" for t in raw.get("tools", [])):
            verb = next((v for v in ["overwrite", "deny", "skip"] if v.upper() in permission), "allow")
            args = {"source_path":"outputs/camus-permission-source.txt","destination_path":"lesson/camus-permission-"+verb+".txt","reason":"Save this generated learning note to the requested workspace path.","overwrite":verb=="overwrite"}
            self.permission_requests.add(permission)
            tool = {"index":0,"id":"camus-permission-export","type":"function","function":{"name":"workspace_export","arguments":json.dumps(args)}}
        elif permission:
            text = "Native permission verification resumed."
        base={"id":"chatcmpl-synthetic","object":"chat.completion","created":int(time.time()),"model":"study-model"}
        if tool:
            chunks=[{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","tool_calls":[tool]},"finish_reason":None}]},{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}]
            self.send("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n",kind="text/event-stream")
        elif raw.get("stream") and "CAMUS_CHAT_CANCEL_CHECK" in last_user:
            # This disposable turn stays live long enough to exercise native Stop.
            self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
            try:
                for index in range(60):
                    if index:time.sleep(.25)
                    chunk={**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Cancellation check is running. " if index==0 else "."},"finish_reason":None}]}
                    self.wfile.write(("data: "+json.dumps(chunk)+"\n\n").encode());self.wfile.flush()
                final={**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Cancellation check was not stopped."},"finish_reason":"stop"}]}
                self.wfile.write(("data: "+json.dumps(final)+"\n\ndata: [DONE]\n\n").encode());self.wfile.flush()
            except (BrokenPipeError,ConnectionResetError):
                pass
        elif raw.get("stream") and "CONTINUOUS_BACKGROUND_ACCEPTANCE" in last_user:
            # Flush a real partial stream, then complete while its native UI is hidden.
            self.send_response(200);self.send_header("Content-Type","text/event-stream");self.end_headers()
            for index,content in enumerate(["Working through this. ","Synthetic background verification completed."]):
                if index:time.sleep(5)
                chunk={**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":content},"finish_reason":None}]}
                self.wfile.write(("data: "+json.dumps(chunk)+"\n\n").encode());self.wfile.flush()
            final={**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}
            self.wfile.write(("data: "+json.dumps(final)+"\n\ndata: [DONE]\n\n").encode());self.wfile.flush()
        elif raw.get("stream"):
            chunks=[{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":text},"finish_reason":None}]},{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            self.send("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n",kind="text/event-stream")
        else:self.send({**base,"choices":[{"index":0,"message":{"role":"assistant","content":text},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}})
if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0",9001),Handler).serve_forever()

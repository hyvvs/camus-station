"""Synthetic OpenAI-compatible model ONLY for the disposable acceptance stack."""
from http.server import BaseHTTPRequestHandler,HTTPServer
import json,time
class Handler(BaseHTTPRequestHandler):
    permission_requests = set()
    def log_message(self,*args):pass
    def send(self,value,status=200,kind="application/json"):
        raw=value.encode() if isinstance(value,str) else json.dumps(value).encode()
        self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.headers.get("Authorization")!="Bearer synthetic-fixture-key":return self.send({"error":"Unauthorized"},401)
        if self.path=="/v1/models":self.send({"object":"list","data":[{"id":"study-model","object":"model","owned_by":"synthetic"}]})
        else:self.send({"error":"Not found"},404)
    def do_POST(self):
        if self.headers.get("Authorization")!="Bearer synthetic-fixture-key":return self.send({"error":"Unauthorized"},401)
        if self.path!="/v1/chat/completions":return self.send({"error":"Not found"},404)
        length=int(self.headers.get("Content-Length",0))
        if length>2*1024*1024:return self.send({"error":"Too large"},413)
        raw=json.loads(self.rfile.read(length));text="Synthetic transport verification completed."
        inspected=json.dumps(raw.get("messages",[]))
        if "[Conversation skill selection]" in inspected:
            text="What do you already know about fractions?" if "<conversation_skill name=" in inspected else "Fractions describe equal parts of a whole."
        last_user=json.dumps(next((m.get("content","") for m in reversed(raw.get("messages",[])) if m.get("role")=="user"),""))
        if "CONTINUOUS_SCROLL_ACCEPTANCE" in last_user:
            text="\n\n".join(f"Reading section {i+1}. A careful explanation builds understanding from evidence, examples, and questions before moving on to the next idea." for i in range(60))
        permission = next((str(m.get("content", "")) for m in reversed(raw.get("messages", [])) if m.get("role")=="user" and "CAMUS_NATIVE_PERMISSION_" in str(m.get("content", ""))), "")
        exported = any(m.get("role")=="tool" and "camus-permission-export" in str(m.get("tool_call_id", "")) for m in raw.get("messages", []))
        tool = None
        if permission and permission not in self.permission_requests and not exported and any(t.get("function", {}).get("name")=="workspace_export" for t in raw.get("tools", [])):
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
HTTPServer(("0.0.0.0",9001),Handler).serve_forever()

"""Synthetic OpenAI-compatible model ONLY for the disposable acceptance stack."""
from http.server import BaseHTTPRequestHandler,HTTPServer
import json,time
class Handler(BaseHTTPRequestHandler):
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
        base={"id":"chatcmpl-synthetic","object":"chat.completion","created":int(time.time()),"model":"study-model"}
        if raw.get("stream"):
            chunks=[{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":text},"finish_reason":None}]},{**base,"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            self.send("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n",kind="text/event-stream")
        else:self.send({**base,"choices":[{"index":0,"message":{"role":"assistant","content":text},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}})
HTTPServer(("0.0.0.0",9001),Handler).serve_forever()

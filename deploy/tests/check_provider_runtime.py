"""Run the optional runtime against a local protocol fixture in the private API image."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]

CHECK = r"""
import asyncio, json, os, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Lock, Thread
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
import base64

from deeptutor.services.setup.init import init_user_directories
init_user_directories()
import camus_providers
from deeptutor.api.routers._partners_channel_schema import all_channel_schemas
from deeptutor.partners.bus.events import OutboundMessage
from deeptutor.partners.bus.queue import MessageBus
from deeptutor.partners.channels.manager import ChannelManager, send_with_retry
from deeptutor.partners.config.schema import ChannelsConfig

room = "!study:localhost"
sender = "@reader:localhost"
# A one-pixel image, unrelated to the learner's files.
png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
maximum = len(png)
allowed = {"enabled": True, "access_token": "fixture-only", "user_id": "@camus:localhost",
           "allow_from": [sender], "sync_stop_grace_seconds": 1}


class Server(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, status=200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # A stopped channel closes its pending long poll. The cancellation
            # case below also deliberately closes an in-flight HTTP request.
            if "/sync" not in self.path and not self.server.held.is_set():
                raise

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.endswith("/config") and "/media/" in path:
            return self.reply({"m.upload.size": maximum})
        if "/download/" in path:
            self.server.downloads.append(path.rsplit("/", 1)[-1])
            data = png + (b"!" if path.endswith("/long") else b"")
            self.send_response(200)
            self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if not path.endswith("/sync"):
            return self.reply({}, 404)
        if self.server.transient.is_set():
            time.sleep(.15)
            return self.reply({"errcode":"M_UNKNOWN","error":"private-detail"},400)
        if self.server.reject.is_set():
            self.server.denials += 1
            self.server.rejected.set()
            time.sleep(.1)
            return self.reply({"errcode":"M_UNKNOWN_TOKEN","error":"private-detail fixture-only"},401)
        count = self.server.count = self.server.count + 1
        events = []
        if count == 1:
            for n, user in enumerate(("@other:localhost", sender)):
                events.append({"type": "m.room.message", "event_id": f"$message{n}", "sender": user,
                               "origin_server_ts": 1000, "content": {"body": "chapter", "msgtype": "m.text"}})
        elif count == 2:
            # Drop an in-flight long poll and require the *same* cursor on retry.
            self.server.cursor = parse_qs(urlsplit(self.path).query).get("since")
            self.close_connection = True
            return
        elif count == 3:
            self.server.resumed = parse_qs(urlsplit(self.path).query).get("since")
            for key, size in (("scan", maximum), ("blocked", maximum+1), ("long", maximum)):
                events.append({"type": "m.room.message", "event_id": "$"+key, "sender": sender,
                               "origin_server_ts": 1001, "content": {
                               "body": key+".png", "msgtype":"m.image", "url":"mxc://localhost/"+key,
                               "info":{"mimetype":"image/png","size":size}}})
        else:
            time.sleep(.15)
        self.reply({"next_batch": "b" + str(count),
                    "rooms": {"join": {room: {"timeline": {"events": events, "limited": False},
                                              "state": {"events": []}}}}})

    def do_POST(self):
        path = urlsplit(self.path).path
        data = self.rfile.read(int(self.headers["Content-Length"]))
        if path.endswith("/upload") and "/media/" in path:
            self.server.uploads.append((self.headers.get("Content-Type"), data))
            return self.reply({"content_uri":"mxc://localhost/reply"})
        item = json.loads(data)
        if path.endswith("/keys/upload"):
            return self.reply({"one_time_key_counts": {"signed_curve25519": 50}})
        if path.endswith("/keys/query"):
            return self.reply({"device_keys": {}, "failures": {}})
        if path == "/v1/embeddings":
            inputs = item["input"]
            n = len(inputs) if isinstance(inputs, list) and not isinstance(inputs[0], int) else 1
            with self.server.count_lock:
                self.server.embedding_calls += 1
                self.server.vectors += n
            if self.server.pause:
                self.server.held.set()
                self.server.release.wait(15)
            return self.reply({"object": "list", "model": item["model"], "data": [
                {"object": "embedding", "index": i, "embedding": [1.0] + [0.0] * (30 if self.server.mismatch else 31)} for i in range(n)
            ], "usage": {"prompt_tokens": 3, "total_tokens": 3}})
        if path != "/v1/chat/completions":
            return self.reply({"error": "Unsupported fixture route"}, 404)
        text = str(item["messages"]).lower()
        answer = "Camus studies a lighthouse in Oran."
        if "high_level_keywords" in text:
            answer = json.dumps({"high_level_keywords":["study"],"low_level_keywords":["Camus","Oran"]})
        elif "follow_up_queries" in text:
            # DRIFT validates its primer and its follow-up against distinct schemas.
            key = "intermediate_answer" if "intermediate_answer" in text else "response"
            answer = json.dumps({key:answer,"score":95,
                                 "follow_up_queries":["Where is the lighthouse in Oran?"]})
        elif "points" in text and "score" in text and "description" in text and "rating_explanation" not in text:
            answer = json.dumps({"points":[{"description":answer,"score":95}]})
        elif item.get("response_format") or "community report" in text:
            answer = json.dumps({"title": "Coast", "summary": "Camus studies Oran.", "rating": 3.0,
                      "rating_explanation": "A coastal city.", "findings": [
                      {"summary": "Lighthouse", "explanation": "A lighthouse stands near Oran."}]})
        elif "<|#|>" in text:
            answer = ("entity<|#|>Camus<|#|>person<|#|>Camus is a writer.\n"
                      "entity<|#|>Oran<|#|>location<|#|>Oran is a city.\n"
                      "relation<|#|>Camus<|#|>Oran<|#|>study<|#|>Camus studies Oran.\n<|COMPLETE|>")
        elif "entity_types" in text or "tuple_delimiter" in text or "<|>" in text:
            answer = ('("entity"<|>"CAMUS"<|>"PERSON"<|>"Camus is a writer.")##'
                      '("entity"<|>"ORAN"<|>"GEO"<|>"Oran is a city.")##'
                      '("relationship"<|>"CAMUS"<|>"ORAN"<|>"Camus studies Oran."<|>9)<|COMPLETE|>')
        with self.server.count_lock:
            self.server.chats += 1
        if item.get("stream"):
            base = {"id":"chatcmpl-fixture","object":"chat.completion.chunk","created":1000,"model":item["model"]}
            events = [{**base, "choices":[{"index":0,"delta":change,"finish_reason":reason}]}
                      for change, reason in (({"role":"assistant","content":answer},None),({},"stop"))]
            data = ("".join("data: "+json.dumps(e)+"\n\n" for e in events)+"data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.reply({"id":"chatcmpl-fixture","object":"chat.completion","created":1000,"model":item["model"],
                    "choices":[{"index":0,"message":{"role":"assistant","content":answer},"finish_reason":"stop"}],
                    "usage":{"prompt_tokens":4,"completion_tokens":9,"total_tokens":13}})

    def do_PUT(self):
        item = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "/send/" in self.path:
            self.server.attempts += 1
            if self.server.attempts == 1:
                return self.reply({"errcode": "M_FORBIDDEN", "error": "fixture"}, 403)
            self.server.messages.append(item)
            return self.reply({"event_id": "$response"})
        self.reply({})


async def matrix(server):
    schema = all_channel_schemas()["matrix"]
    assert schema["available"] and "access_token" in schema["secret_fields"]
    env = dict(os.environ, PYTHONPATH="/opt/camus-workers/matrix:/app")
    script = '''
import json
from deeptutor.api.routers._partners_channel_schema import channel_schema_payload
from deeptutor.partners.channels.matrix import MatrixChannel
print(json.dumps(channel_schema_payload(MatrixChannel)))
'''
    expected = json.loads(__import__("subprocess").check_output(
        [sys.executable, "-B", "-c", script], env=env).splitlines()[-1])
    assert schema == dict(expected, available=True)
    config = {**allowed, "homeserver": f"http://127.0.0.1:{server.server_port}"}
    bus = MessageBus()
    def manager(section):
        return ChannelManager(ChannelsConfig.model_validate({"matrix": section}), bus,
                              partner_id="test-partner")
    assert not manager(dict(config, allow_from=[])).channels
    channel = manager(config).channels["matrix"]
    try:
        await channel.start()
        assert channel.is_running and channel.partner_id == "test-partner"
        incoming = await asyncio.wait_for(bus.consume_inbound(), 9)
        assert incoming.sender_id == sender and incoming.content == "chapter" and incoming.chat_id == room
        assert incoming.actor is None and incoming.metadata["event_id"] == "$message1"
        msg = OutboundMessage("matrix", room, "**summary**",
                              metadata={"thread_root_event_id":"$thread", **incoming.metadata})
        await send_with_retry(channel, msg, retry_delays=(.1,))
        assert server.attempts == 2 and len(server.messages) == 1
        result = server.messages[0]
        assert result["body"] == msg.content and "summary" in result["formatted_body"]
        assert result["m.relates_to"]["event_id"] == "$thread"
        received = {}
        for _ in range(3):
            photo = await asyncio.wait_for(bus.consume_inbound(), 18)
            received[photo.metadata["event_id"]] = photo
        assert server.cursor == server.resumed == ["b1"]
        assert server.downloads == ["scan","long"] and bus.inbound.empty()
        for key in ["$blocked","$long"]:
            assert not received[key].media and "too large" in received[key].content
        scan = received["$scan"]
        assert len(scan.media) == 1 and len(scan.metadata["attachments"]) == 1
        path = Path(scan.media[0])
        assert path.parent == channel.media_dir() and path.read_bytes() == png
        large = path.with_name("oversize.png")
        large.write_bytes(png + b"!")
        await channel.send(OutboundMessage("matrix", room, "", media=[str(path),str(path),str(large)],
                                           metadata={"thread_root_event_id":"$thread", **scan.metadata}))
        assert server.uploads == [("image/png", png)], server.uploads
        assert len(server.messages) == 3
        image, warning = server.messages[1:]
        assert image["msgtype"] == "m.image" and image["url"] == "mxc://localhost/reply"
        assert image["info"]["size"] == maximum and image["m.relates_to"]["event_id"] == "$thread"
        assert image["m.relates_to"]["m.in_reply_to"]["event_id"] == "$scan"
        assert "oversize.png" in warning["body"] and "too large" in warning["body"]
        print("PASS Matrix sync cursor recovery, Partner media, size caps, duplicate paths and threaded image", flush=True)
        original = channel.worker.process
        await channel.stop()
        assert original.returncode == 0 and not channel.is_running
        await channel.start()
        assert channel.is_running and channel.worker.process is not original
        await channel.send(OutboundMessage("matrix", room, "after restart"))
        assert len(server.messages) == 4 and server.messages[-1]["body"] == "after restart"
        assert bus.inbound.empty()
        channel.worker.process.kill()
        await asyncio.wait_for(channel.worker.receiver, 4)
        await asyncio.sleep(0)
        assert not channel.is_running and channel.setup_state["status"] == "error"
        await channel.start()
        assert channel.is_running
        # A listener can start before the homeserver accepts the account.
        await channel.stop()
        server.reject.set()
        owned = manager(config)
        channel = owned.channels["matrix"]
        await owned._start_channel("matrix", channel)
        assert await asyncio.to_thread(server.rejected.wait, 6)
        async def state(status):
            for _ in range(80):
                current = owned.get_status()["matrix"]
                if current["setup"].get("status") == status:
                    return current
                await asyncio.sleep(.05)
            raise AssertionError(("unexpected Matrix state", current["running"], current["setup"].get("status")))
        rejected = await state("action_required")
        assert not rejected["running"] and "access token" in rejected["setup"]["message"]
        assert "fixture-only" not in repr(rejected) and "private-detail" not in repr(rejected)
        await asyncio.wait_for(channel.worker.process.wait(), 6)
        assert server.denials == 1
        server.reject.clear()
        await owned._start_channel("matrix", channel)
        recovered = await state("running")
        assert recovered["running"] and "message" not in recovered["setup"]
        await channel.send(OutboundMessage("matrix", room, "after correction"))
        assert len(server.messages) == 5 and server.messages[-1]["body"] == "after correction"
        assert bus.inbound.empty()
        print("PASS Matrix rejected sync, redacted action, corrected account and delivery", flush=True)
        recovered_worker = channel.worker
        server.transient.set()
        retry = await state("connecting")
        assert retry["running"] and "private-detail" not in repr(retry)
        server.transient.clear()
        assert (await state("running"))["setup"] == {"status": "running"}
        assert channel.worker is recovered_worker
        server.reject.set()
        revoked = await state("action_required")
        assert not revoked["running"] and "fixture-only" not in repr(revoked)
        await asyncio.wait_for(recovered_worker.process.wait(), 6)
        assert server.denials == 2
        await channel.stop()
        server.reject.clear()
        print("PASS Matrix transient sync recovers in place and account revocation stops polling", flush=True)
        # Neither an unavailable SDK nor a missing device may silently degrade.
        attempts = server.count
        owned = manager(dict(config, e2ee_enabled=True))
        channel = owned.channels["matrix"]
        await owned._start_channel("matrix", channel)
        needs_crypto = await state("action_required")
        assert not needs_crypto["running"] and "encryption" in needs_crypto["setup"]["message"]
        assert channel.config.e2ee_enabled and channel.worker is None and server.count == attempts
        if Path("/opt/camus-workers/matrix/matrix-encryption.txt").is_file():
            assert "device ID" in needs_crypto["setup"]["message"]
            script = '''
import tempfile
from nio import Client, ClientConfig
from nio.crypto.attachments import encrypt_attachment, decrypt_attachment
with tempfile.TemporaryDirectory() as folder:
    def reopen():
        client = Client("@camus:localhost", "TEST", store_path=folder,
                        config=ClientConfig(encryption_enabled=True, store_sync_tokens=True))
        client.restore_login("@camus:localhost", "TEST", "fixture-only")
        assert client.olm is not None
        return client.olm.account.identity_keys
    assert reopen() == reopen()
data = b"study fixture"
encrypted, info = encrypt_attachment(data)
assert encrypted != data
assert decrypt_attachment(encrypted, info["key"]["k"], info["hashes"]["sha256"], info["iv"]) == data
'''
            __import__("subprocess").run([sys.executable, "-B", "-c", script], env=env, check=True, timeout=15)
            owned = manager(dict(config, e2ee_enabled=True, device_id="TEST"))
            channel = owned.channels["matrix"]
            for _ in range(2):
                await owned._start_channel("matrix", channel)
                assert (await state("running"))["running"] and channel.config.e2ee_enabled
                await channel.stop()
            assert server.count > attempts
            print("PASS Matrix encryption store reopen, attachment round trip and native sync restart", flush=True)
        else:
            assert "compatible worker" in needs_crypto["setup"]["message"]
        print("PASS Matrix encryption remains enabled and prevents any unencrypted fallback", flush=True)
    finally:
        await channel.stop()
    print("PASS Matrix schema, Partner isolation, allow list, inbound, retry, single threaded reply, stop, process loss and restart")


async def graphs(server):
    last = (0, 0, 0)

    def usage(phase):
        # Record only aggregate HTTP counts. A batch may embed several inputs.
        nonlocal last
        with server.count_lock:
            counts = (server.chats, server.embedding_calls, server.vectors)
        text, batches, inputs = (a-b for a,b in zip(counts, last))
        print(f"LOCAL {phase} text={text} embedding_calls={batches} vector_inputs={inputs}", flush=True)
        last = counts

    from pathlib import Path
    from deeptutor.services.config import get_model_catalog_service
    from deeptutor.services.rag.factory import list_pipelines
    from deeptutor.services.rag.service import RAGService
    from deeptutor.services.config.knowledge_base_config import KnowledgeBaseConfigService
    from deeptutor.services.rag.pipelines.graphrag.compatibility import probe_active_completion_model
    from deeptutor.services.rag.preflight import engine_preflight
    service = get_model_catalog_service()
    catalog = service.load()
    base = f"http://127.0.0.1:{server.server_port}/v1"
    for kind, model, url in (("llm", "gpt-4o-mini", base),
                             ("embedding", "text-embedding-3-small", base + "/embeddings")):
        item = {"id": model, "name": model, "model": model}
        if kind == "embedding":
            item["dimension"] = 32
        profile = {"id": "test-" + kind, "name": "Offline " + kind,
                   "binding": "openai", "base_url": url, "api_key": "synthetic-fixture-key", "models": [item]}
        bucket = catalog["services"][kind]
        bucket["profiles"].append(profile)
        bucket.update(active_profile_id=profile["id"], active_model_id=model)
    service.save(catalog)
    from deeptutor.services.config import get_runtime_settings_service
    settings = get_runtime_settings_service()
    settings.save_lightrag({**settings.load_lightrag(), "role_models": {
        "base": {"profile_id": "test-llm", "model_id": "gpt-4o-mini"}}})
    before = service.load()
    providers = {row["id"]:row for row in list_pipelines()}
    for name in ("lightrag","graphrag"):
        assert providers[name]["configured"]
        assert engine_preflight(name)["ok"]
    probe = await probe_active_completion_model()
    assert probe["compatible"], probe
    usage("preflight")
    print("PASS GraphRAG structured model check via the saved catalog",flush=True)
    source = Path("/tmp/coast.txt")
    source.write_text("Camus is a writer. Camus studies a lighthouse in Oran. Oran is a port city.")
    for name, mode in (("lightrag","naive"),("graphrag","basic")):
        root = Path("/tmp/kbs") / name
        (root / "coast").mkdir(parents=True)
        bindings = KnowledgeBaseConfigService(root / "kb_config.json")
        bindings.set_kb_config("coast", {"rag_provider": name})
        pipeline = RAGService(kb_base_dir=str(root))
        indexed = []
        progress = []
        ok = await pipeline.initialize("coast", [str(source)], indexed_file_callback=indexed.extend,
                                       progress_callback=lambda n,total:progress.append((n,total)))
        assert ok and indexed and Path(indexed[0]).name == source.name, (ok,indexed)
        if name == "lightrag":
            assert (1,1) in progress, progress
        usage(name + "/index")
        print("PASS",name,"document indexed with receipt",flush=True)
        saved = bindings.get_kb_config("coast")
        assert saved["embedding_selection"]["model_id"] == "text-embedding-3-small"
        pipeline = RAGService(kb_base_dir=str(root))
        if name == "graphrag":
            from deeptutor.services.rag.pipelines.graphrag.errors import GraphRagEmbeddingDimensionError
            server.mismatch = True
            try:
                await pipeline.add_documents("coast", [str(source)])
            except GraphRagEmbeddingDimensionError:
                print("PASS GraphRAG rejected incompatible vectors before appending",flush=True)
            else:
                raise AssertionError("Wrong embedding dimensions were accepted")
            finally:
                server.mismatch = False
            usage(name + "/incompatible-append")
        # Each worker must cancel its own pending call without damaging the published KB.
        server.held, server.release = Event(), Event()
        server.pause = True
        request = asyncio.create_task(pipeline.search("Cancel this lookup", "coast", mode=mode, rewrite=False))
        try:
            assert await asyncio.to_thread(server.held.wait, 30)
            request.cancel()
            try:
                await asyncio.wait_for(request, 8)
            except asyncio.CancelledError:
                print("PASS cancelled",name,"lookup during an embedding request",flush=True)
            else:
                raise AssertionError("Retrieval ignored cancellation")
        finally:
            server.pause = False
            server.release.set()
        usage(name + "/cancel")
        pipeline = RAGService(kb_base_dir=str(root))
        result = await pipeline.search("What did Camus study?", "coast", mode=mode, rewrite=False)
        assert result["provider"] == name
        assert bindings.get_kb_config("coast")["embedding_selection"] == saved["embedding_selection"]
        assert not result.get("error_type") and result["answer"] and result.get("sources"),result
        assert "Oran" in json.dumps(result["sources"]), result
        assert result["mode"] == mode
        usage(name + "/" + mode)
        print("PASS",name,"reopen and retrieval with sources",flush=True)
        for variant in (("local","global","hybrid","mix") if name == "lightrag" else ("local","global","drift")):
            reply = await pipeline.search("What did Camus study?", "coast", mode=variant, rewrite=False)
            assert reply.get("mode") == variant and reply["provider"] == name, reply
            assert not reply.get("error_type") and reply["answer"] and reply.get("sources"), reply
            assert "Oran" in json.dumps(reply["sources"]), reply
            assert bindings.get_kb_config("coast")["embedding_selection"] == saved["embedding_selection"]
            usage(name + "/" + variant)
            print("PASS",name,variant,"query with sources",flush=True)
    assert service.load() == before and server.chats > 1 and server.vectors > 1


with ThreadingHTTPServer(("127.0.0.1", 0), Server) as server:
    server.count_lock = Lock()
    server.chats = server.embedding_calls = server.vectors = 0
    server.held, server.release, server.pause = Event(), Event(), False
    server.reject, server.rejected, server.transient = Event(), Event(), Event()
    server.denials = 0
    server.count = server.attempts = 0
    server.messages, server.uploads, server.downloads = [], [], []
    server.mismatch = False
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        asyncio.run(asyncio.wait_for(matrix(server), 90))
        if os.environ.get("CAMUS_MATRIX_ONLY") != "1":
            asyncio.run(asyncio.wait_for(graphs(server), 425))
    finally:
        server.shutdown()
assert not set(sys.modules).intersection({"nio","lightrag","graphrag"})
print("PASS API imports stayed isolated")
"""


def run(image, development=False, matrix_only=False):
    mounts = ["-e", "CAMUS_MATRIX_ONLY=1"] if matrix_only else []
    if development:
        mounts.extend(["-v", f"{ROOT / 'services/native-engine'}:/bridge:ro"])
        for path in (ROOT / "services/provider-workers").glob("*.py"):
            mounts.extend(["-v", f"{path}:/opt/camus-workers/{path.name}:ro"])
    subprocess.run([
        "docker", "run", "--rm", "-i", "--network=none", "--pull=never", "--read-only",
        # The base image can carry a Compose project label from the original build.
        "--label", "com.docker.compose.project=camus-provider-fixture",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--init",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=384m",
        "--tmpfs", "/app/data:rw,noexec,nosuid,size=192m,uid=1000,gid=1000,mode=0700",
        "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", "-e", "CAMUS_LOCAL_WORKSPACE=1",
        "-e", "PYTHONPATH=/opt/camus-workers:/bridge:/app", *mounts,
        "--entrypoint", "python", image, "-B", "-",
    ], input=CHECK.encode(), timeout=550, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--development", action="store_true", help="Mount the current first-party adapters")
    parser.add_argument("--matrix-only", action="store_true", help="Run the local channel checks separately")
    args = parser.parse_args()
    run(args.image, args.development, args.matrix_only)

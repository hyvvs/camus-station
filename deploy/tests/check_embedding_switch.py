"""Switch embedding providers under real native ingestion, rebuild and retrieval.

Use disposable data, local HTTP providers and a generated two-page PDF. The
providers deliberately invert the first two axes of the same-size vector.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent.parent


def isolated(packaged):
    sys.path.insert(0, str(ROOT / "deploy"))
    from native_rollout import API_IMAGE

    image = API_IMAGE
    mounts = []
    if packaged:
        receipt = ROOT / ".phase0-artifacts/desktop-runtime-candidate.private.json"
        candidate = json.loads(receipt.read_text(encoding="utf-8"))
        if candidate["scope"] != "private-local-personal-only":
            raise ValueError("Expected private packaged runtime")
        image = candidate["images"]["tutor"]["image"]
        if image != "sha256:4d597efe5f78f8dac4a9c07923efd62f2f885ad42a87385963248adb90d89b32":
            raise ValueError("Review updated packaged runtime before exercising it")
    else:
        mounts = ["--mount", f"type=bind,source={ROOT / 'services/native-engine'},target=/bridge,readonly"]
    subprocess.run([
        "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=192m,mode=1777",
        "--tmpfs", "/app/data:rw,noexec,nosuid,size=128m,mode=1777",
        *mounts, "--mount", f"type=bind,source={Path(__file__).resolve()},target=/check.py,readonly",
        "-e", "HOME=/tmp", "-e", "PYTHONPATH=/bridge:/app", "-e", "CAMUS_TEST_EMBEDDING=ephemeral",
        "--entrypoint", "python", image, "-B", "/check.py", "--inside",
    ], check=True, timeout=160)


async def exercise(cold=None):
    from contextlib import ExitStack
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from io import BytesIO
    from threading import Event, Thread

    from fastapi import BackgroundTasks, FastAPI, UploadFile
    from httpx import ASGITransport, AsyncClient
    from reportlab.pdfgen.canvas import Canvas
    from catalog_writes import install_catalog_writes, settings
    from deeptutor.services.setup.init import init_user_directories
    init_user_directories()
    from deeptutor.api.routers import knowledge
    from deeptutor.knowledge.indexing_run import visible_run
    from deeptutor.services.rag.embedding_binding import default_selection, binding_status
    from deeptutor.tools.rag_tool import rag_search

    root = knowledge._current_kb_base_dir()
    assert root.resolve().is_relative_to("/app/data")
    pdf = BytesIO()
    canvas = Canvas(pdf, invariant=1)
    terms = ["Indigo", "Saffron"]
    references = ["ID2468", "SF1357"]
    for word, value in zip(terms, references):
        canvas.drawString(72, 720, f"{word} beacon reference is {value}.")
        canvas.showPage()
    canvas.save()
    source = pdf.getvalue()
    digest = hashlib.sha256(source).hexdigest()
    app = FastAPI()

    async def fixture_admin():
        pass

    install_catalog_writes(app, fixture_admin, lambda: True)
    calls = []
    started, release = Event(), Event()
    release.set()

    class Endpoint(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            slot = self.server.slot
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            auth = self.headers.get("Authorization")
            expected = self.path == "/v1/embeddings" and data.get("model") == "book-vector"
            valid = expected and auth == "Bearer " + self.server.key
            if expected and self.server.previous and auth == "Bearer " + self.server.previous:
                calls.append("revoked" if self.server.revoke else "overlap")
                if self.server.revoke:
                    self.send_error(401, "Retired test credential")
                    return
                valid = True
            if slot == "local":
                valid = (self.path == "/api/embed" and data.get("model") == "book-vector"
                         and "Authorization" not in self.headers)
            calls.append(slot if valid else "wrong-credential-or-request")
            if not valid or self.server.reject:
                self.send_error(401, "Rejected test credential")
                return
            started.set()
            if not release.wait(25):
                self.send_error(504)
                return
            items = data["input"]
            if isinstance(items, str):
                items = [items]
            vectors = []
            for index, item in enumerate(items):
                axis = next((i for i, t in enumerate(terms) if t.lower() in item.lower()), 2)
                if slot == "second" and axis < 2:
                    axis = 1 - axis
                vectors.append({"object": "embedding", "index": index,
                                "embedding": [float(i == axis) for i in range(32)]})
            body = json.dumps({"object": "list", "model": data["model"], "data": vectors,
                               "usage": {"prompt_tokens": 4, "total_tokens": 4}}).encode()
            if slot == "local":
                body = json.dumps({"model": data["model"], "embeddings": [v["embedding"] for v in vectors]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    service = settings.get_model_catalog_service()
    catalog = service.load()
    bucket = catalog["services"]["embedding"]
    bucket.update(profiles=[], active_profile_id="first", active_model_id="first-model")
    servers = {}

    def selection(slot):
        return {"profile_id": slot, "model_id": slot + "-model"}

    async def edit(route, body):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api:
            view = (await api.get("/api/settings/camus/review")).json()["catalog"]
            encoded = json.dumps(view, sort_keys=True, separators=(",", ":")).encode()
            assert b"synthetic-" not in encoded
            response = await api.post("/api/settings/camus/apply/" + route, json=body,
                                      headers={"If-Match": '"' + hashlib.sha256(encoded).hexdigest() + '"'})
            assert response.status_code == 200, (route, response.status_code, response.text[:240])

    async def choose(slot):
        await edit("registry", {"kind": "default", "service": "embedding", **selection(slot)})
        assert default_selection() == selection(slot)

    async def index(kb, target=None):
        tasks = BackgroundTasks()
        if target is None:
            result = await knowledge.create_knowledge_base(
                tasks, name=kb, files=[UploadFile(filename="beacons.pdf", file=BytesIO(source))],
                rag_provider="llamaindex", pageindex_mode="", search_mode="", rel_paths=None,
                indexing_llm="", embedding_model="", storage_workspace_id=None,
            )
        else:
            result = await knowledge.reindex_knowledge_base(
                kb, tasks, indexing_llm="", config_fingerprint="", embedding_model=json.dumps(selection(target))
            )
        assert result["task_id"]
        await tasks()

    def binding(kb, slot):
        manager = knowledge.get_kb_manager()
        entry = manager._load_config()["knowledge_bases"][kb]
        assert entry["embedding_selection"] == selection(slot), (kb, entry.get("embedding_selection"))
        assert binding_status(entry)[0] == "ready"
        assert hashlib.sha256((root / kb / "raw/beacons.pdf").read_bytes()).hexdigest() == digest
        return entry["embedding_signature"]

    async def query(kb, page=1):
        answer = await rag_search(terms[page] + " beacon reference", kb, kb_base_dir=str(root),
                                  provider="llamaindex", top_k=1)
        [hit] = answer["sources"]
        assert hit["source_digest"] == digest and hit["page_index"] == page
        assert hit["document_key"] == "beacons.pdf"
        assert terms[page] in hit["evidence_text"] and references[page] in hit["evidence_text"]

    # Some native readers do synchronous work on their event loop. Keep the
    # Settings client independent and wait for an actual HTTP request.
    async def during(operation, current, change, *, old_key_event=None):
        calls.clear()
        started.clear()
        release.clear()
        worker = asyncio.create_task(asyncio.to_thread(asyncio.run, operation))
        try:
            if not await asyncio.to_thread(started.wait, 15):
                release.set()
                await worker
                raise AssertionError(("No embedding request", calls))
            await change()
            assert not worker.done()
        finally:
            release.set()
            await worker
        assert calls[0] == current, calls
        evidence = {current, old_key_event} if old_key_event else {current}
        assert set(calls) == evidence, calls

    if cold:
        binding("atlas", cold)
        await query("atlas", 0)
        await query("atlas", 1)
        return

    async def reopen(expected="second"):
        calls.clear()
        await asyncio.to_thread(subprocess.run, [sys.executable, "-B", __file__, "--read", expected],
                                timeout=40, check=True)
        assert set(calls) == {expected}, calls

    async def update_profile(**fields):
        profiles = service.load()["services"]["embedding"]["profiles"]
        profile = next(item for item in profiles if item["id"] == "second")
        await edit("provider", {"service": "embedding", "profile": {**profile, **fields}})

    with ExitStack() as stack:
        for slot in ("first", "second", "local"):
            server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Endpoint))
            server.slot, server.key, server.reject = slot, "synthetic-" + slot, False
            server.previous, server.revoke = None, False
            servers[slot] = server
            Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            local = slot == "local"
            path = "api/embed" if local else "v1/embeddings"
            bucket["profiles"].append({
                "id": slot, "name": slot,
                "binding": "ollama" if local else "openai", "api_key": "" if local else server.key,
                "base_url": f"http://127.0.0.1:{server.server_port}/{path}",
                "models": [{"id": slot + "-model", "name": "Book", "model": "book-vector", "dimension": 32}],
            })
        service.apply(catalog)
        await during(index("atlas"), "first", lambda: choose("second"))
        original = binding("atlas", "first")
        await query("atlas")
        assert set(calls) == {"first"}
        print("PASS active import and existing source retained original provider and citation", flush=True)
        calls.clear()
        await index("folio")
        replacement = binding("folio", "second")
        assert original != replacement and set(calls) == {"second"}, calls
        await during(query("folio", 0), "second", lambda: choose("first"))
        await asyncio.gather(query("atlas", 0), query("folio", 1))
        assert set(calls) == {"first", "second"}, calls
        print("PASS new source used replacement, active search and concurrent citations stayed scoped", flush=True)
        await choose("second")
        await during(index("atlas", "second"), "second", lambda: choose("first"))
        assert binding("atlas", "second") == replacement
        assert default_selection() == selection("first")
        calls.clear()
        await query("atlas")
        assert set(calls) == {"second"}, calls
        print("PASS explicit rebuild selected a different vector space and survived another default change", flush=True)

        async def rotate(key, revoke=True):
            await update_profile(api_key=key)
            server = servers["second"]
            server.previous, server.key, server.revoke = server.key, key, revoke

        await during(query("atlas", 0), "second", lambda: rotate("synthetic-rotated"))
        await query("atlas", 1)
        assert binding("atlas", "second") == replacement
        await reopen()
        print("PASS rotated credential on a bound search, both pages correct in a fresh reader", flush=True)

        servers["first"].reject = True
        calls.clear()
        try:
            await index("atlas", "first")
        finally:
            servers["first"].reject = False
        run = visible_run(root / "atlas")
        assert run["state"] in {"failed", "partial"} and set(calls) == {"first"}, (run["state"], calls)
        assert "synthetic-" not in json.dumps(run)
        calls.clear()
        await query("atlas", 0)
        assert set(calls) == {"second"}, calls
        await reopen()
        print("PASS failed replacement preserved the last published index, file and citations", flush=True)

        # A URL edit on the bound profile changes vector identity even with
        # identical model name and dimension. Never fall back to the default.
        url = f"http://127.0.0.1:{servers['second'].server_port}/v1/embeddings"
        changed = f"http://127.0.0.1:{servers['first'].server_port}/v1/embeddings"
        await during(query("atlas", 1), "second", lambda: update_profile(base_url=changed))
        entries = knowledge.get_kb_manager()._load_config()["knowledge_bases"]
        for kb in ("atlas", "folio"):
            assert binding_status(entries[kb])[0] == "changed"
        calls.clear()
        try:
            answer = await rag_search("Indigo beacon reference", "atlas", kb_base_dir=str(root),
                                      provider="llamaindex", top_k=1)
        except ValueError as exc:
            assert "re-index" in str(exc).lower(), str(exc)
        else:
            assert not answer.get("sources") and "re-index" in str(answer).lower(), str(answer)[:250]
        assert not calls, calls
        await update_profile(base_url=url)
        await reopen()
        print("PASS live search finished, incompatible endpoint refused, original access restored", flush=True)

        calls.clear()
        await index("atlas", "first")
        assert binding("atlas", "first") == original and set(calls) == {"first"}, calls
        await reopen("first")
        print("PASS retry on the formerly rejected provider published a complete readable index", flush=True)

        # A rebuild can issue multiple calls. Saving a credential in Settings
        # and a provider withdrawing the old credential are distinct events.
        await during(index("atlas", "second"), "second", lambda: rotate("synthetic-rebuild"),
                     old_key_event="revoked")
        run = visible_run(root / "atlas")
        assert run["state"] in {"failed", "partial"} and "synthetic-" not in json.dumps(run), run["state"]
        assert binding("atlas", "first") == original
        await reopen("first")
        calls.clear()
        await index("atlas", "second")
        assert binding("atlas", "second") == replacement and set(calls) == {"second"}, calls
        await reopen()
        print("PASS mid-rebuild revocation kept the published index and retry used the new key", flush=True)

        await during(index("atlas", "second"), "second", lambda: rotate("synthetic-next", revoke=False),
                     old_key_event="overlap")
        servers["second"].revoke = True
        assert binding("atlas", "second") == replacement
        await reopen()
        print("PASS overlapping keys let the active rebuild finish and next reader used the new key", flush=True)

        await during(index("atlas", "local"), "local", lambda: choose("second"))
        await reopen("local")
        calls.clear()
        await query("folio")
        assert set(calls) == {"second"}, calls
        print("PASS local Ollama rebuild and fresh retrieval sent no credential, sibling index unchanged", flush=True)


if __name__ == "__main__":
    if os.getenv("CAMUS_TEST_EMBEDDING") == "ephemeral" and Path(__file__) == Path("/check.py"):
        assert sys.argv[1:] in (["--inside"], ["--read", "first"], ["--read", "second"], ["--read", "local"])
        asyncio.run(exercise(sys.argv[2] if sys.argv[1] == "--read" else None))
    elif sys.argv[1:] in ([], ["--packaged"]):
        isolated(bool(sys.argv[1:]))
    else:
        raise SystemExit("Use the disposable runner")

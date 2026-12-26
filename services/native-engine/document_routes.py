"""Private native Knowledge page jobs, accessible only through a fresh grant."""
import hashlib
import hmac
from importlib.metadata import version
import os
import re
from pathlib import Path
import sqlite3

from fastapi import Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

import document_index as index

ROOT = Path("/app/data/.camus-knowledge-pages")
ACTIONS = {"status", "step", "cancel", "resume", "retry", "search", "overview", "page", "verify", "semantic-info", "vectors", "semantic"}


def validate(action, opts):
    allowed = {"sha256"}
    required = set()
    if action in {"step", "retry", "resume", "cancel"}:
        required.add("cursor")
    if action in {"step", "retry", "resume", "page", "verify", "search", "overview", "semantic-info", "vectors", "semantic"}:
        allowed.update(("first", "last"))
    if action in {"vectors", "semantic"}:
        required.add("profile")
    if action == "vectors":
        required.add("nextPassage")
    if action in {"search", "overview", "semantic"}:
        required.add("query")
    if action in {"page", "verify"}:
        required.add("page")
    if action == "verify":
        required.update(("start", "quote", "citationId"))
        allowed.add("query")  # Recompute chapter bounds for linked-note verification.
    if action != "status":
        required.add("sha256")
    if action not in ACTIONS or not isinstance(opts, dict) or not required <= opts.keys() <= allowed | required:
        raise index.Refused(400)
    for k, v in opts.items():
        if k in {"sha256", "citationId", "profile"}:
            if not isinstance(v, str) or not index.HEX.fullmatch(v):
                raise index.Refused(400)
        elif k in {"query", "quote"}:
            if not isinstance(v, str) or not v.strip() or len(v) > (512 if k == "query" else 1400):
                raise index.Refused(400)
        elif type(v) is not int or not 0 <= v < 2**53:
            raise index.Refused(400)


async def stage(request, folder, expected, ext, unit):
    size = int(request.headers["x-expected-bytes"])
    if not 0 < size <= index.MAX_BYTES:
        raise index.Refused(413)
    with index.writer(ROOT) as lock:
        folder.mkdir(mode=0o700, exist_ok=True)
        incoming = folder / "incoming"
        incoming.unlink(missing_ok=True)
        await run_in_threadpool(index.reserve, ROOT, size + 16 * 1024**2)
        digest = hashlib.sha256()
        try:
            with incoming.open("xb") as sink:
                count = 0
                async for chunk in request.stream():
                    count += len(chunk)
                    if count > size:
                        raise index.Refused(409)
                    digest.update(chunk)
                    await run_in_threadpool(sink.write, chunk)
                sink.flush()
                await run_in_threadpool(os.fsync, sink.fileno())
            if count != size or (expected and expected != digest.hexdigest()):
                raise index.Refused(409)
            if ext:
                return await run_in_threadpool(index.prepare_units, lock, folder, digest.hexdigest(), ext, unit)
            return await run_in_threadpool(index.prepare, lock, folder, digest.hexdigest())
        finally:
            incoming.unlink(missing_ok=True)


def install_document_routes(app, require_learning, auth_enabled):
    async def private(request: Request):
        secret = os.environ.get("GATEWAY_INTERNAL_SECRET", "")
        if (os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or not auth_enabled() or len(secret) < 32 or
                not hmac.compare_digest(secret.encode(), request.headers.get("x-gateway-internal-secret", "").encode())):
            raise HTTPException(404, "Not found")

    @app.post("/internal/camus/connected", include_in_schema=False,
              dependencies=[Depends(private), Depends(require_learning)])
    async def connected_source(request: Request):
        from connected_knowledge import connected
        return await connected(await request.json())

    @app.post("/internal/camus/documents/{action}", include_in_schema=False,
              dependencies=[Depends(private), Depends(require_learning)])
    async def documents(request: Request, action: str):
        from deeptutor.services.rag.source_pages import SOURCE_SCHEMA_VERSION
        parser = f"native-pdf-{version('PyMuPDF')}/pages-{SOURCE_SCHEMA_VERSION}/passages-3"
        try:
            kind = request.headers.get("x-document-kind")
            if kind and action not in {"storage","clear-cache"}:
                from document_units import operate_units
                return await run_in_threadpool(operate_units, ROOT, dict(request.headers), action,
                                               await request.json(), validate)
            ext = request.headers.get("x-document-format", "")
            unit = {"pptx":"slide", "epub":"chapter"}.get(ext, "section")
            if ext:
                if not re.fullmatch("[a-z0-9]{1,16}", ext):
                    raise index.Refused(422)
                parser = f"native-reading-file-{ext}-" + ("3" if ext in {"docx", "pptx"} else "2")
            if kind:
                from document_units import parser_for
                parser = parser_for(kind)
            folder = index.location(ROOT, request.headers["x-source-id"], request.headers["x-version-id"], parser)
            if action in {"storage", "clear-cache"}:
                options = await request.json()
                if not isinstance(options,dict) or set(options) != ({"cacheToken"} if action == "clear-cache" else set()):
                    raise index.Refused(400)
                token = options.get("cacheToken")
                if action == "clear-cache" and (not isinstance(token,str) or not index.HEX.fullmatch(token)):
                    raise index.Refused(400)
                return await run_in_threadpool(index.storage, ROOT, folder, token)
            if action == "prepare":
                result = await stage(request, folder, request.headers.get("x-content-sha256"), ext, unit)
            else:
                opts = await request.json()
                validate(action, opts)
                result = await run_in_threadpool(index.operate, ROOT, folder, action, opts)
            return {**result, "parser": parser, **({"unit": unit} if ext else {})}
        except index.Refused as error:
            raise HTTPException(error.status, "Document operation unavailable") from None
        except (KeyError, ValueError, UnicodeError):
            raise HTTPException(400, "Invalid document request") from None
        except sqlite3.Error as error:
            code = getattr(error, "sqlite_errorcode", 0) & 255
            if code in {sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT} or "no such table" in str(error):
                raise HTTPException(410, "Index needs rebuilding") from None
            if code == sqlite3.SQLITE_FULL:
                raise HTTPException(507, "Local storage is low") from None
            raise HTTPException(503, "Document storage unavailable") from None
        except OSError as error:
            raise HTTPException(507 if error.errno == 28 else 503, "Storage unavailable") from None

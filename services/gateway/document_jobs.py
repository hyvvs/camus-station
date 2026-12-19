"""Run one native Knowledge operation against the exact saved study selection."""
import hashlib
from time import monotonic

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from material_resolution import material_body, segment

ERRORS = {
    400: "Check the document request",
    401: "Reopen your workspace",
    403: "Access to this source changed",
    404: "This document or its indexing service is unavailable",
    409: "Review the original edition and refresh its indexing status",
    410: "This search index is damaged. Clear its local index and index the source again",
    412: "Recheck the embedding model and the selected range before semantic search",
    424: "Choose an embedding model in Settings or use keyword search",
    502: "Embedding failed. Check the embedding model or use keyword search",
    413: "This document exceeds the local indexing budget",
    416: "Choose a range within this edition",
    422: "Choose a readable, supported document without password protection",
    429: "Another document batch is running. Retry shortly",
    507: "Local storage is low. Free space before continuing",
}


def check(response):
    if response.status_code != 200:
        status = response.status_code
        raise HTTPException(status if status in ERRORS else 503,
                            ERRORS.get(status, "Document service unavailable. Retry this batch"))


async def authorized_bytes(stream, size, revalidate):
    """Bound stale access during long reads and hold the final chunk until checked."""
    total = since_check = 0
    deadline = monotonic() + 5
    last = None
    async for chunk in stream.aiter_bytes(128 * 1024):
        total += len(chunk)
        if total > size:
            raise HTTPException(409, ERRORS[409])
        since_check += len(chunk)
        if since_check >= 8 * 1024**2 or monotonic() >= deadline:
            await revalidate()
            since_check = 0
            deadline = monotonic() + 5
        if last is not None:
            yield last
        last = chunk
    if total != size:
        raise HTTPException(409, ERRORS[409])
    await revalidate()
    if last is not None:
        yield last


async def dispatch(service, principal, row, pointer, action, options, revalidate):
    ref = row["reference"]
    pair = ref["engine"], ref["kind"]
    resolver = service.resolver
    if action in {"storage", "clear-cache"}:
        headers = {"X-Source-Id": row["sourceId"], "X-Version-Id": row["versionId"],
                   "X-Gateway-Internal-Secret": resolver.config.internal_secret}
        if (ref["kind"] in {"notebook","stage","book"} or
                (ref["kind"] == "reading-material" and row["metadata"]["mediaType"].split(";")[0].lower() != "application/pdf")):
            headers["X-Document-Kind"] = ref["kind"]
        elif row["metadata"].get("documentFormat"):
            headers["X-Document-Format"] = row["metadata"]["documentFormat"]
        async with resolver.tutor_client(principal) as native:
            response = await native.post("/internal/camus/documents/"+action, headers=headers, json=options)
            check(response)
            return response.json()
    if pair == ("classroom", "stage"):
        from lesson_source import manifest, fetch_units
        headers = {"X-Source-Id": row["sourceId"], "X-Version-Id": row["versionId"],
                   "X-Document-Kind": "stage", "X-Gateway-Internal-Secret": resolver.config.internal_secret}
        async with resolver.classroom_client(principal) as classroom, resolver.tutor_client(principal) as native:
            revision, ids = await manifest(classroom, ref["id"])
            if revision != row["version"]["value"]:
                raise HTTPException(409, ERRORS[409])
            payload = dict(id=ref["id"], revision=revision, ids=ids, options=options)
            for attempt in range(2):
                response = await native.post("/internal/camus/documents/"+action,
                                             headers=headers, json=payload, timeout=55)
                check(response)
                result = response.json()
                if "requestUnits" not in result:
                    return result
                if attempt:
                    raise HTTPException(409, ERRORS[409])
                await revalidate()
                payload["scenes"] = await fetch_units(classroom, ref["id"], ids, result["requestUnits"],
                                                      revalidate=revalidate)
                # Reconfirm the whole selection and session after fetching
                # scenes, before giving the worker any text for embedding.
                await revalidate()
    if pair in {("tutor", "book"), ("tutor", "notebook")} or (pair == ("tutor", "reading-material") and
                                     row["metadata"]["mediaType"].split(";")[0].lower() != "application/pdf"):
        headers = {"X-Source-Id": row["sourceId"], "X-Version-Id": row["versionId"],
                   "X-Document-Kind": ref["kind"], "X-Gateway-Internal-Secret": resolver.config.internal_secret}
        async with resolver.tutor_client(principal) as native:
            response = await native.post("/internal/camus/documents/"+action,
                                         params={"dt_workspace": pointer.workspace.id}, headers=headers,
                                         json={"id": ref["id"], "revision": row["version"]["value"],
                                               "options": options}, timeout=55)
            check(response)
            return response.json()
    size = row["metadata"]["bytes"]
    if not 0 < size <= 256 * 1024**2:
        raise HTTPException(413, ERRORS[413])
    key = segment(ref["id"])
    if pair[0] == "tutor":
        path = ("/files/library/" + key + "/download" if pair[1] == "file"
                else "/api/reading/materials/" + key + "/raw")
        if pair[1] == "knowledge-document":
            from knowledge_document import resolve_member
            path, version = await resolve_member(resolver, principal, pointer, {}, download=True)
            if version != row["version"]["value"]:
                raise HTTPException(409, ERRORS[409])
        params = {"dt_workspace": pointer.workspace.id}
        original = resolver.tutor_client
        expected = row["version"]["value"] if pair[1] == "file" else None
    else:
        path = "/api/materials/" + key + "/original"
        params = {"sessionId": pointer.workspace.id} if pointer.workspace else {}
        original = resolver.classroom_client
        expected = None
    headers = {"X-Source-Id": row["sourceId"], "X-Version-Id": row["versionId"],
               "X-Gateway-Internal-Secret": resolver.config.internal_secret}
    if row["metadata"].get("documentFormat"):
        headers["X-Document-Format"] = row["metadata"]["documentFormat"]
    endpoint = "/internal/camus/documents/" + action
    async with resolver.tutor_client(principal) as native:
        # Only the internal request carries the gateway secret. The original
        # download retains its own engine's credentials and workspace scope.
        if action == "prepare":
            if options:
                raise HTTPException(400, ERRORS[400])
            headers["X-Expected-Bytes"] = str(size)
            if expected:
                headers["X-Content-Sha256"] = expected
            async with original(principal) as source, source.stream("GET", path, params=params, timeout=60) as stream:
                check(stream)
                response = await native.post(endpoint, headers=headers,
                                             content=authorized_bytes(stream, size, revalidate), timeout=90)
        else:
            if not expected or action == "verify":
                # Neither a Reading revision nor Classroom metadata proves bytes.
                digest = hashlib.sha256()
                async with original(principal) as source, source.stream("GET", path, params=params, timeout=60) as stream:
                    check(stream)
                    async for chunk in authorized_bytes(stream, size, revalidate):
                        digest.update(chunk)
                if expected and expected != digest.hexdigest():
                    raise HTTPException(409, ERRORS[409])
                expected = digest.hexdigest()
            if options.get("sha256", expected) != expected or (action != "status" and "sha256" not in options):
                raise HTTPException(409, ERRORS[409])
            response = await native.post(endpoint, headers=headers, json={**options, "sha256": expected}, timeout=55)
        check(response)
        result = response.json()
        if not isinstance(result, dict) or (expected and result.get("sha256", expected) != expected):
            raise HTTPException(409, ERRORS[409])
        return result


def register_documents(app, service, write_dependency, enabled, still_current):
    from study_evidence import Evidence
    reader = Evidence()
    from source_comparison import register as register_comparisons
    register_comparisons(app,service,write_dependency,enabled,still_current,reader)
    from section_lesson import register as register_synthesis
    register_synthesis(app, service, write_dependency, enabled, still_current, reader)
    from chat_collection import register as register_collections
    register_collections(app,service,write_dependency,enabled,still_current,reader)
    from connected_study import register as register_connected
    register_connected(app, service, write_dependency, enabled, still_current)
    from study_citations import register as register_citations
    register_citations(app,service,write_dependency,enabled,still_current)
    from source_course import register as register_courses
    register_courses(app)
    from source_discussion import register as register_discussion
    register_discussion(app, service, write_dependency, enabled, still_current)
    from bound_chats import register as register_chats
    register_chats(app, service, write_dependency, enabled, still_current)

    @app.post("/gateway/study-context/materials/evidence/{action}")
    async def evidence(request: Request, action: str, principal=Depends(write_dependency)):
        return await operate(request, action, principal, service.capture, scoped=True)

    @app.post("/gateway/study-context/materials/library/turn/{action}")
    async def passage_turn(request: Request, action: str, principal=Depends(write_dependency)):
        if action not in {"review", "generate", "pin-review", "pin", "lesson-review", "lesson", "course-review", "course"}:
            raise HTTPException(404, "Unknown study operation")
        return await operate(request, action, principal, service.turn_capture, scoped=True)

    @app.post("/gateway/study-context/materials/library/knowledge")
    async def knowledge(request: Request, principal=Depends(write_dependency)):
        from knowledge_document import list_originals
        enabled(principal)
        context, selection = await material_body(request)
        result = await list_originals(service, principal, context, selection)
        still_current(request, principal)
        return JSONResponse(result, headers={"Cache-Control": "private, no-store"})

    @app.post("/gateway/study-context/materials/library/capture")
    async def library_source(request: Request, principal=Depends(write_dependency)):
        enabled(principal)
        context, selection, revision = await material_body(request, with_revision=True)
        result = await service.library_capture(principal, revision, context, selection)
        still_current(request, principal)
        return JSONResponse(result, headers={"Cache-Control": "private, no-store"})

    @app.post("/gateway/study-context/materials/library/documents/{action}")
    async def library(request: Request, action: str, principal=Depends(write_dependency)):
        return await operate(request, action, principal, service.library_capture)

    @app.post("/gateway/study-context/materials/documents/{action}")
    async def documents(request: Request, action: str, principal=Depends(write_dependency)):
        return await operate(request, action, principal, service.capture)

    async def operate(request, action, principal, capture, *, scoped=False):
        enabled(principal)
        if action in {"storage", "clear-cache"} and capture != service.library_capture:
            raise HTTPException(404, "Open the source in your library to manage its index")
        if not scoped and action not in {"storage", "clear-cache", "prepare", "status", "step", "cancel", "resume", "retry", "page", "search", "verify",
                           "semantic-info", "vectors", "semantic"}:
            raise HTTPException(404, "Unknown document operation")
        context, selection, revision, doc = await material_body(request, with_revision=True, with_document=True)
        if not isinstance(doc, dict) or set(doc) != {"sourceId", "versionId", "options"} or not isinstance(doc["options"], dict):
            raise HTTPException(400, ERRORS[400])
        args = principal, revision, context, selection
        snapshot = await capture(*args, metadata=True)
        still_current(request, principal)
        rows = snapshot["sources"]
        index = next((i for i, row in enumerate(rows)
                      if row["sourceId"] == doc["sourceId"] and row["versionId"] == doc["versionId"]), None)
        if snapshot["policy"] != "selected" or index is None:
            raise HTTPException(409, "Select this exact source and edition first")
        row = rows[index]
        ref = row["reference"]
        if not ((ref["engine"] == "tutor" and ref["kind"] in {"file", "reading-material", "book", "notebook", "knowledge-document"}) or
                (ref["engine"] == "classroom" and ref["kind"] == "stage") or
                (ref["engine"] == "classroom" and ref["kind"] == "material" and row["metadata"]["kind"] == "source")):
            raise HTTPException(422, ERRORS[422])

        async def revalidate():
            if scoped and await request.is_disconnected():
                raise HTTPException(409, "Study request canceled")
            still_current(request, principal)
            if await capture(*args, metadata=True) != snapshot:
                raise HTTPException(409, ERRORS[409])
            still_current(request, principal)

        async def execute(operation, options, guard):
            return await dispatch(service, principal, row, selection.references[index], operation, options, guard)

        try:
            if scoped:
                result = await reader.read(service, principal, snapshot, row, action, doc["options"],
                                           revalidate, execute, selection=selection)
            else:
                result = await execute(action, doc["options"], revalidate)
        except (httpx.HTTPError, ValueError, UnicodeError, RecursionError):
            raise HTTPException(503, "Document service unavailable. Retry this batch") from None
        # The scoped reader already rechecked the selection and destination.
        if scoped:
            still_current(request, principal)
        else:
            await revalidate()
        return JSONResponse({**result, "sourceId": row["sourceId"], "versionId": row["versionId"],
                             "revision": revision}, headers={"Cache-Control": "private, no-store"})

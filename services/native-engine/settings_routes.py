"""Mount original configuration handlers missing from the limited desktop profile.

No algorithm, store initialization, migration or optional module activation.
Full native deployments keep their original routes.
"""
import asyncio
import hashlib
import os
from fastapi.responses import JSONResponse
from fastapi import APIRouter, Depends, HTTPException
from fastapi.routing import APIRoute
from starlette.routing import Match


PARSING_CONTRACTS = (("GET", "/document-parsing"), ("PUT", "/document-parsing"),
    ("POST", "/document-parsing/test"), ("POST", "/document-parsing/docling/test"),
    ("POST", "/document-parsing/tika/test"), ("POST", "/document-parsing/install"),
    ("POST", "/document-parsing/models/download"), ("GET", "/document-parsing/job/status"),
    ("POST", "/document-parsing/job/cancel"), ("GET", "/mineru"), ("PUT", "/mineru"),
    ("POST", "/mineru/test"), ("POST", "/mineru/models/download"),
    ("GET", "/mineru/models/download/status"), ("POST", "/mineru/models/download/cancel"))
VIDEO_CONTRACTS = (("GET", ""), ("PUT", ""), ("POST", "/test-invidious"))


def install_memory_settings(app, native_router, require_learning, auth_enabled):
    install_native_settings(app, native_router, "/api/memory", (("GET", "/settings"), ("PUT", "/settings")), require_learning, auth_enabled)


def install_memory_editor(app, require_learning, auth_enabled):
    """Use the same store and per-file lock as native L2 and L3 manual writes."""
    from deeptutor.api.routers.memory import _validate_layer, _validate_doc_key, get_memory_store
    from deeptutor.modules.catalog import module_enabled
    from deeptutor.services.file_io import atomic_write_text

    async def editable(layer: str, key: str, _=Depends(require_learning)):
        if (os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or not auth_enabled()
                or not module_enabled("memory")):
            raise HTTPException(404, "Not found")
        _validate_doc_key(_validate_layer(layer), key)
        store = get_memory_store()
        return store, store._path(layer, key)

    def snapshot(store, path, layer, key):
        content = store.read_raw(layer, key)
        # Bind the comparison to the owner's native path. The file remains
        # plain Markdown. No revision database or copy of past content.
        revision = hashlib.sha256((str(path) + "\0" + content).encode()).hexdigest()
        return {"content": content, "revision": revision}

    route = "/api/memory/doc/{layer}/{key}/checked"
    private = {"Cache-Control": "private, no-store"}

    @app.get(route, include_in_schema=False)
    async def read(layer: str, key: str, target=Depends(editable)):
        return JSONResponse(await asyncio.to_thread(snapshot, *target, layer, key), headers=private)

    @app.put(route, include_in_schema=False)
    async def save(layer: str, key: str, payload: dict, target=Depends(editable)):
        store, path = target
        if set(payload) != {"content", "revision"} or not all(isinstance(v, str) for v in payload.values()):
            raise HTTPException(400, "Reopen the original document.")

        def commit():
            current = snapshot(store, path, layer, key)
            if current["revision"] != payload["revision"]:
                raise HTTPException(409, "Memory changed. Review the saved version.", headers=private)
            if current["content"] != payload["content"]:
                atomic_write_text(path, payload["content"])
            return snapshot(store, path, layer, key)

        async def locked():
            async with store._lock_for(path):
                return await asyncio.to_thread(commit)

        # A dropped connection must not release the lock while the native
        # atomic write is still running in a thread.
        return JSONResponse(await asyncio.shield(locked()), headers=private)


def install_native_settings(app, native_router, prefix, contracts, require_native, auth_enabled):

    async def desktop_only():
        if os.environ.get("CAMUS_LOCAL_WORKSPACE") != "1" or not auth_enabled():
            raise HTTPException(404, "Not found")

    selected = APIRouter()
    for method, path in contracts:
        if any(route.matches({"type":"http", "method":method, "path":prefix+path,
                              "root_path":"", "headers":[], "query_string":b""})[0] == Match.FULL
               for route in app.routes):
            continue
        candidates = [route for route in native_router.routes if isinstance(route, APIRoute)
                      and route.path == path and route.methods == {method}]
        if len(candidates) != 1:
            raise RuntimeError("Pinned native settings contract changed")
        selected.routes.append(candidates[0])
    if selected.routes:
        app.include_router(selected, prefix=prefix,
                           dependencies=[Depends(desktop_only), Depends(require_native)])

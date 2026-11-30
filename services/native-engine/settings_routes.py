"""Mount original configuration handlers missing from the limited desktop profile.

No algorithm, store initialization, migration or optional module activation.
Full native deployments keep their original routes.
"""
import os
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

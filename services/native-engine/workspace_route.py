"""Private, fixed-owner seam on the existing unpublished native API."""
import hmac
import os
import time
from fastapi import HTTPException,Request
from fastapi.responses import JSONResponse

def install_workspace_route(app,auth_loader):
    @app.post("/internal/camus/workspace-session",include_in_schema=False)
    async def workspace_session(request:Request):
        secret=os.environ.get("GATEWAY_INTERNAL_SECRET","")
        supplied=request.headers.get("x-gateway-internal-secret","")
        if os.environ.get("CAMUS_LOCAL_WORKSPACE")!="1" or len(secret)<32 or not hmac.compare_digest(secret.encode(),supplied.encode()):
            raise HTTPException(404,"Not found")
        if request.url.hostname not in {"tutor","tutor-core-api","127.0.0.1","localhost"}:raise HTTPException(404,"Not found")
        if await request.body() not in (b"",b"{}"):raise HTTPException(400,"Identity parameters are not accepted")
        auth=auth_loader()
        if not auth.AUTH_ENABLED or auth.POCKETBASE_ENABLED or not auth.AUTH_USERNAME:
            raise HTTPException(503,"The native workspace owner is not configured")
        user=auth.get_user_info(auth.AUTH_USERNAME)
        if not user or user.get("role")!="admin" or user.get("disabled") or not user.get("id"):
            raise HTTPException(503,"The native workspace owner is unavailable")
        token=auth.create_token(auth.AUTH_USERNAME,"admin",user["id"])
        return JSONResponse({"token":token,"username":auth.AUTH_USERNAME,"userId":user["id"],"expiresAt":int(time.time()+auth.TOKEN_EXPIRE_HOURS*3600)},
                            headers={"Cache-Control":"no-store","Pragma":"no-cache"})

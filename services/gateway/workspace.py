"""Direct personal workspace; explicit loopback-only owner overlay.

A trusted Caddy request plus same-origin CSRF opens an opaque browser session.
The unchanged native issuer authenticates the same pre-existing owner ID.
"""
import asyncio
import hmac
import re
import secrets
import time
import httpx
from fastapi import HTTPException,Request,Response
from chatgpt import ConnectionError

class LocalWorkspace:
    def __init__(self,app,config):self.app,self.config=app,config;self.transport=None
    async def cached_session(self,client):
        saved=self.app.state.connection_vault.get(self.config.local_subject,"runtime","native-workspace")
        if saved and saved.get("expiresAt",0)>time.time()+120:
            check=await client.get(self.config.deeptutor_api_origin+"/api/auth/status",headers={"Authorization":"Bearer "+saved["token"]})
            if self.verified(check):return saved
        return None
    async def native_session(self):
        vault=self.app.state.connection_vault;owner=self.config.local_subject
        try:
            async with httpx.AsyncClient(timeout=8,follow_redirects=False,trust_env=False,transport=self.transport) as client:
                # Reusing a natively verified existing credential is read-only.
                # A mint lease left by a stopped worker must not block it.
                cached=await self.cached_session(client)
                if cached:return cached
                holder=secrets.token_hex(16);deadline=time.monotonic()+15
                while not vault.acquire(owner,"workspace-native",holder,seconds=45):
                    if time.monotonic()>deadline:raise ConnectionError("workspace_busy","Your workspace is opening. Try again.",503)
                    await asyncio.sleep(.05)
                try:
                    # A concurrent issuer may have refreshed while we waited.
                    cached=await self.cached_session(client)
                    if cached:return cached
                    saved=vault.get(owner,"runtime","native-workspace")
                    response=await client.post(self.config.deeptutor_api_origin+"/internal/camus/workspace-session",headers={"X-Gateway-Internal-Secret":self.config.internal_secret})
                    if response.status_code!=200:raise ValueError("native session unavailable")
                    value=response.json()
                    if not isinstance(value,dict) or value.get("username")!=self.config.local_username or not isinstance(value.get("userId"),str) or not isinstance(value.get("expiresAt"),int) or value["expiresAt"]<=time.time()+120 or not isinstance(value.get("token"),str) or not re.fullmatch(r"[A-Za-z0-9._-]{8,8192}",value["token"]):
                        raise ValueError("native proof invalid")
                    check=await client.get(self.config.deeptutor_api_origin+"/api/auth/status",headers={"Authorization":"Bearer "+value["token"]})
                    if not self.verified(check):raise ValueError("native proof rejected")
                    return vault.put(owner,"runtime","native-workspace",value,saved["revision"] if saved else 0)
                finally:vault.release(owner,"workspace-native",holder)
        except (httpx.HTTPError,ValueError,KeyError,TypeError):
            raise ConnectionError("workspace_unavailable","Your learning engine is not ready. Try opening the workspace again.",503) from None
    def verified(self,response):
        if response.status_code!=200:return False
        data=response.json()
        return isinstance(data,dict) and data.get("enabled") is True and data.get("authenticated") is True and data.get("username")==self.config.local_username and data.get("is_admin") is True

def register_workspace(app,config):
    from app import _origin,_principal,_require_origin,_csrf,_cookies,_set_native_cookie
    service=LocalWorkspace(app,config);app.state.local_workspace=service
    @app.get("/gateway/auth/mode")
    def mode(request:Request):
        _origin(request)
        return {"mode":"local-workspace" if config.local_workspace else "account"}
    @app.post("/gateway/workspace/open")
    async def open_workspace(request:Request,response:Response):
        if not config.local_workspace:raise HTTPException(404,"Not found")
        _require_origin(request)
        supplied=request.headers.get("x-gateway-internal-secret","")
        if not hmac.compare_digest(supplied.encode(),config.internal_secret.encode()):raise HTTPException(403,"Trusted local edge required")
        _csrf(request)
        if await request.body() not in (b"",b"{}"):raise HTTPException(400,"No account selection is required")
        native=await service.native_session();sessions=app.state.gateway_sessions
        current=_principal(request,optional=True)
        if not current or sessions.native_token_for_session(current)!=native["token"]:
            if current:sessions.revoke_session(current)
            token,csrf=sessions.issue(_origin(request),native["token"])
            _cookies(response,config,token,csrf)
        if _origin(request)==config.target_origins.get("tutor"):_set_native_cookie(response,config,native["token"])
        return {"authenticated":True,"mode":"local-workspace","refreshAfter":min(native["expiresAt"]-120,int(time.time())+1800)}

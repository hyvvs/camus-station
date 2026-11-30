"""Return to an explicitly linked local workspace through verified ChatGPT identity.

Unknown identities never inherit the existing local owner's data. The opaque
HttpOnly selector chooses a previously owner-linked registration; it grants no
session. A fresh verified OAuth round trip and a live native identity are required.
"""
import hashlib
import secrets
import time
import httpx
from fastapi import Request
from fastapi.responses import HTMLResponse,JSONResponse
from chatgpt import ConnectionError
from connections import connection_body

COOKIE="camus_chatgpt_registration"
def digest(value):return hashlib.sha256(value.encode()).hexdigest()

class ChatGPTLogin:
    def __init__(self,app,config):self.app,self.config=app,config;self.transport=None
    def remember(self,response,owner,account):
        record=self.app.state.connection_vault.get(owner,"chatgpt",account)
        if not record or not record.get("native_ciphertext"):return
        selector=secrets.token_urlsafe(48)
        self.app.state.connection_vault.put("_login","registration",digest(selector),{"owner":owner,"account":account,"expires":time.time()+30*86400},0)
        response.set_cookie(COOKIE,selector,max_age=30*86400,path="/gateway/chatgpt",httponly=True,secure=self.config.secure_cookies,samesite="lax")
    def registration(self,request):
        selector=request.cookies.get(COOKIE,"")
        if not 32<=len(selector)<=128:return None
        link=self.app.state.connection_vault.get("_login","registration",digest(selector))
        if not link or link["expires"]<time.time() or link["owner"]!=self.config.local_subject:return None
        record=self.app.state.connection_vault.get(link["owner"],"chatgpt",link["account"])
        if not record or not record.get("native_ciphertext"):return None
        return link
    async def finish(self,request,raw):
        from app import _cookies
        if set(raw)!={"ticket"} or not isinstance(raw["ticket"],str) or not 32<=len(raw["ticket"])<=128:raise ConnectionError("invalid_ticket","Start a new ChatGPT sign-in.",403)
        vault=self.app.state.connection_vault;key=digest(raw["ticket"]);value=vault.get("_login","ticket",key)
        selector=request.cookies.get(COOKIE,"")
        if not value or value["expires"]<time.time() or value.get("used") or not secrets.compare_digest(value["selector"],digest(selector)):
            raise ConnectionError("invalid_ticket","Start a new ChatGPT sign-in in this browser.",403)
        # Consume before network work. Replay never creates another session.
        vault.put("_login","ticket",key,{**value,"used":True},value["revision"])
        link=self.registration(request)
        if not link or (link["owner"],link["account"])!=(value["owner"],value["account"]):raise ConnectionError("invalid_ticket","This workspace registration is unavailable.",403)
        record=vault.get(link["owner"],"chatgpt",link["account"]);sessions=self.app.state.gateway_sessions
        try:
            native=sessions._decrypt_native(record["native_ciphertext"],link["owner"])
            if not native or not self.config.deeptutor_api_origin:raise ValueError("native session missing")
            async with httpx.AsyncClient(timeout=10,follow_redirects=False,trust_env=False,transport=self.transport) as client:
                response=await client.get(self.config.deeptutor_api_origin+"/api/auth/profile",headers={"Authorization":"Bearer "+native})
            if response.status_code!=200 or response.json().get("username")!=self.config.local_username:raise ValueError("native identity expired")
        except (httpx.HTTPError,ValueError,KeyError):
            raise ConnectionError("workspace_reauthorization","Sign in with your local workspace account once, then reconnect ChatGPT to renew its workspace link.",401) from None
        sessions.revoke_all(link["owner"])
        token,csrf=sessions.issue(self.config.authority_origin,encrypted_native=record["native_ciphertext"])
        result=JSONResponse({"authenticated":True,"destination":"/"});_cookies(result,self.config,token,csrf)
        self.remember(result,link["owner"],link["account"])
        return result


def register_chatgpt_login(app,config):
    from app import _origin,_require_origin,_csrf
    service=ChatGPTLogin(app,config);app.state.chatgpt_login=service
    @app.get("/gateway/chatgpt/sign-in/available")
    def available(request:Request):
        _origin(request)
        return {"available":not config.local_workspace and bool(service.registration(request))}
    @app.post("/gateway/chatgpt/sign-in/start")
    async def start(request:Request):
        if config.local_workspace:raise ConnectionError("direct_workspace","Open your workspace directly and connect ChatGPT in Settings.",409)
        _require_origin(request);_csrf(request)
        if await connection_body(request)!={}:raise ConnectionError("invalid_request","Start sign-in from this browser.")
        link=service.registration(request)
        if not link:raise ConnectionError("workspace_link_required","Sign in locally first and connect ChatGPT in Connections & models.",409)
        sessions=app.state.gateway_sessions;source="chatgpt:"+(request.client.host if request.client else "unknown")
        if not sessions.login_allowed(source):raise ConnectionError("attempt_limit","Too many sign-in attempts. Try again later.",429)
        sessions.login_failure(source)
        result=app.state.chatgpt.begin(link["owner"],link["account"])
        job=app.state.chatgpt.jobs[result["attempt"]];job.update(mode="login",selector=digest(request.cookies[COOKIE]))
        # Anonymous callers never receive an identity token in an authorize URL.
        from urllib.parse import urlsplit,parse_qsl,urlencode,urlunsplit
        url=urlsplit(result["authorizeUrl"])
        result["authorizeUrl"]=urlunsplit((url.scheme,url.netloc,url.path,urlencode([(k,v) for k,v in parse_qsl(url.query) if k!="id_token_hint"]),""))
        return result
    @app.get("/gateway/chatgpt/finish")
    def finish_page(request:Request):
        _origin(request);nonce=secrets.token_urlsafe(24)
        # The ticket stays in a fragment, is removed immediately, and is never
        # sent in URLs, referrers, access logs or third-party resources.
        script="""(async()=>{const ticket=new URLSearchParams(location.hash.slice(1)).get('ticket');history.replaceState(null,'',location.pathname);const status=document.getElementById('status');try{const c=await fetch('/gateway/auth/csrf',{credentials:'same-origin',cache:'no-store'});const csrf=await c.json();const r=await fetch('/gateway/chatgpt/sign-in/finish',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf.csrfToken},body:JSON.stringify({ticket})});const result=await r.json();if(!r.ok)throw new Error(result.detail||'Sign-in could not finish.');location.replace('/');}catch(e){status.textContent=e.message;}})();"""
        html=f'<!doctype html><html><head><meta charset="utf-8"><title>Continue to Camus</title></head><body><p id="status" role="status">Finishing workspace sign-in...</p><a href="/sign-in">Return to sign in</a><script nonce="{nonce}">{script}</script></body></html>'
        return HTMLResponse(html,headers={"Content-Security-Policy":f"default-src 'none'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"})
    @app.post("/gateway/chatgpt/sign-in/finish")
    async def finish(request:Request):
        _require_origin(request);_csrf(request)
        return await service.finish(request,await connection_body(request))
